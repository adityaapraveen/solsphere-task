#!/usr/bin/env python3
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import sqlite3
import json
import uuid
import csv
import io
from datetime import datetime, timedelta
import os

app = Flask(__name__)
CORS(app)

DB_PATH = 'system_monitor.db'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS machines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine_id TEXT UNIQUE NOT NULL,
            hostname TEXT,
            first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS system_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine_id TEXT NOT NULL,
            timestamp INTEGER NOT NULL,
            system_type TEXT NOT NULL,
            disk_encryption TEXT NOT NULL,
            os_updates TEXT NOT NULL,
            antivirus TEXT NOT NULL,
            sleep_settings TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (machine_id) REFERENCES machines (machine_id)
        )
    ''')
    conn.commit()
    conn.close()

def get_machine_id():
    """Generate a unique machine ID based on system characteristics"""
    import platform
    import socket
    machine_info = f"{platform.node()}-{platform.machine()}-{socket.gethostname()}"
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, machine_info))

@app.route('/api/updates', methods=['POST'])
def receive_update():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Generate machine ID if not provided
        machine_id = get_machine_id()
        hostname = data.get('hostname', 'Unknown')
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Insert or update machine info
        cursor.execute('''
            INSERT OR REPLACE INTO machines (machine_id, hostname, last_seen)
            VALUES (?, ?, CURRENT_TIMESTAMP)
        ''', (machine_id, hostname))
        
        # Insert system check data
        cursor.execute('''
            INSERT INTO system_checks 
            (machine_id, timestamp, system_type, disk_encryption, os_updates, antivirus, sleep_settings)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            machine_id,
            data.get('timestamp', int(datetime.now().timestamp())),
            data.get('system', 'Unknown'),
            data.get('disk_encryption', 'unknown'),
            data.get('os_updates', 'unknown'),
            data.get('antivirus', 'unknown'),
            str(data.get('sleep_settings', 'unknown'))
        ))
        
        conn.commit()
        conn.close()
        
        return jsonify({'status': 'success', 'machine_id': machine_id}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/machines', methods=['GET'])
def get_machines():
    try:
        os_filter = request.args.get('os')
        status_filter = request.args.get('status')
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get latest status for each machine
        query = '''
            SELECT 
                m.machine_id,
                m.hostname,
                m.first_seen,
                m.last_seen,
                sc.system_type,
                sc.disk_encryption,
                sc.os_updates,
                sc.antivirus,
                sc.sleep_settings,
                sc.timestamp as last_check
            FROM machines m
            LEFT JOIN system_checks sc ON m.machine_id = sc.machine_id
            WHERE sc.id IN (
                SELECT MAX(id) FROM system_checks GROUP BY machine_id
            ) OR sc.id IS NULL
        '''
        
        cursor.execute(query)
        results = cursor.fetchall()
        
        machines = []
        for row in results:
            machine = {
                'machine_id': row[0],
                'hostname': row[1],
                'first_seen': row[2],
                'last_seen': row[3],
                'system_type': row[4] or 'Unknown',
                'disk_encryption': row[5] or 'unknown',
                'os_updates': row[6] or 'unknown',
                'antivirus': row[7] or 'unknown',
                'sleep_settings': row[8] or 'unknown',
                'last_check': row[9] or 0,
                'issues': []
            }
            
            # Flag issues
            if machine['disk_encryption'] in ['disabled', 'unknown']:
                machine['issues'].append('Disk encryption disabled/unknown')
            if machine['os_updates'] == 'updates_available':
                machine['issues'].append('OS updates available')
            if machine['antivirus'] in ['inactive', 'none_detected']:
                machine['issues'].append('Antivirus inactive/missing')
            if isinstance(machine['sleep_settings'], str) and machine['sleep_settings'].startswith('warning_'):
                machine['issues'].append(f"Sleep timeout too long: {machine['sleep_settings'].split('_')[1]}min")
            
            # Apply filters
            if os_filter and machine['system_type'].lower() != os_filter.lower():
                continue
            if status_filter:
                if status_filter == 'issues' and not machine['issues']:
                    continue
                elif status_filter == 'healthy' and machine['issues']:
                    continue
            
            machines.append(machine)
        
        conn.close()
        return jsonify(machines), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/machines/<machine_id>/history', methods=['GET'])
def get_machine_history(machine_id):
    try:
        days = int(request.args.get('days', 30))
        since = datetime.now() - timedelta(days=days)
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT timestamp, system_type, disk_encryption, os_updates, antivirus, sleep_settings, created_at
            FROM system_checks 
            WHERE machine_id = ? AND created_at > ?
            ORDER BY timestamp DESC
        ''', (machine_id, since.isoformat()))
        
        results = cursor.fetchall()
        history = []
        for row in results:
            history.append({
                'timestamp': row[0],
                'system_type': row[1],
                'disk_encryption': row[2],
                'os_updates': row[3],
                'antivirus': row[4],
                'sleep_settings': row[5],
                'created_at': row[6]
            })
        
        conn.close()
        return jsonify(history), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/export/csv', methods=['GET'])
def export_csv():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                m.machine_id,
                m.hostname,
                m.last_seen,
                sc.system_type,
                sc.disk_encryption,
                sc.os_updates,
                sc.antivirus,
                sc.sleep_settings,
                sc.timestamp
            FROM machines m
            LEFT JOIN system_checks sc ON m.machine_id = sc.machine_id
            WHERE sc.id IN (
                SELECT MAX(id) FROM system_checks GROUP BY machine_id
            ) OR sc.id IS NULL
        ''')
        
        results = cursor.fetchall()
        
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            'Machine ID', 'Hostname', 'Last Seen', 'System Type',
            'Disk Encryption', 'OS Updates', 'Antivirus', 'Sleep Settings', 'Last Check'
        ])
        
        for row in results:
            writer.writerow(row)
        
        output.seek(0)
        
        # Create a BytesIO object for the response
        mem = io.BytesIO()
        mem.write(output.getvalue().encode('utf-8'))
        mem.seek(0)
        
        conn.close()
        
        return send_file(
            mem,
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'system_monitor_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def get_stats():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Total machines
        cursor.execute('SELECT COUNT(*) FROM machines')
        total_machines = cursor.fetchone()[0]
        
        # Machines with issues
        cursor.execute('''
            SELECT COUNT(DISTINCT m.machine_id) FROM machines m
            LEFT JOIN system_checks sc ON m.machine_id = sc.machine_id
            WHERE sc.id IN (SELECT MAX(id) FROM system_checks GROUP BY machine_id)
            AND (sc.disk_encryption IN ('disabled', 'unknown')
                 OR sc.os_updates = 'updates_available'
                 OR sc.antivirus IN ('inactive', 'none_detected')
                 OR sc.sleep_settings LIKE 'warning_%')
        ''')
        machines_with_issues = cursor.fetchone()[0]
        
        # OS distribution
        cursor.execute('''
            SELECT sc.system_type, COUNT(*) FROM machines m
            LEFT JOIN system_checks sc ON m.machine_id = sc.machine_id
            WHERE sc.id IN (SELECT MAX(id) FROM system_checks GROUP BY machine_id)
            GROUP BY sc.system_type
        ''')
        os_distribution = dict(cursor.fetchall())
        
        conn.close()
        
        return jsonify({
            'total_machines': total_machines,
            'machines_with_issues': machines_with_issues,
            'healthy_machines': total_machines - machines_with_issues,
            'os_distribution': os_distribution
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)