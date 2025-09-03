
import React, { useState, useEffect } from 'react';
import './App.css';

const API_BASE_URL = 'http://localhost:5000/api';

const App = () => {
  const [machines, setMachines] = useState([]);
  const [stats, setStats] = useState({});
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({
    os: '',
    status: ''
  });
  const [sortBy, setSortBy] = useState('last_seen');
  const [sortOrder, setSortOrder] = useState('desc');

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 30000); // Refresh every 30 seconds
    return () => clearInterval(interval);
  }, [filters]);

  const fetchData = async () => {
    try {
      const [machinesRes, statsRes] = await Promise.all([
        fetch(`${API_BASE_URL}/machines?os=${filters.os}&status=${filters.status}`),
        fetch(`${API_BASE_URL}/stats`)
      ]);
      
      const machinesData = await machinesRes.json();
      const statsData = await statsRes.json();
      
      setMachines(machinesData);
      setStats(statsData);
      setLoading(false);
    } catch (error) {
      console.error('Error fetching data:', error);
      setLoading(false);
    }
  };

  const handleSort = (field) => {
    if (sortBy === field) {
      setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
    } else {
      setSortBy(field);
      setSortOrder('desc');
    }
  };

  const sortedMachines = [...machines].sort((a, b) => {
    let aVal = a[sortBy];
    let bVal = b[sortBy];
    
    if (sortBy === 'issues') {
      aVal = a.issues.length;
      bVal = b.issues.length;
    }
    
    if (typeof aVal === 'string') {
      aVal = aVal.toLowerCase();
      bVal = bVal.toLowerCase();
    }
    
    if (sortOrder === 'asc') {
      return aVal > bVal ? 1 : -1;
    } else {
      return aVal < bVal ? 1 : -1;
    }
  });

  const getStatusBadge = (status, type) => {
    const badgeClass = {
      'enabled': 'badge-success',
      'disabled': 'badge-danger',
      'current': 'badge-success',
      'updates_available': 'badge-warning',
      'active': 'badge-success',
      'inactive': 'badge-danger',
      'none_detected': 'badge-warning',
      'unknown': 'badge-secondary'
    };
    
    return `badge ${badgeClass[status] || 'badge-secondary'}`;
  };

  const formatTimestamp = (timestamp) => {
    if (!timestamp) return 'Never';
    const date = new Date(timestamp * 1000);
    return date.toLocaleString();
  };

  const getLastSeenStatus = (lastSeen) => {
    if (!lastSeen) return 'offline';
    const now = new Date();
    const lastSeenDate = new Date(lastSeen);
    const diffMinutes = (now - lastSeenDate) / (1000 * 60);
    
    if (diffMinutes < 30) return 'online';
    if (diffMinutes < 120) return 'warning';
    return 'offline';
  };

  const exportToCsv = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/export/csv`);
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `system_monitor_${new Date().toISOString().split('T')[0]}.csv`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
    } catch (error) {
      console.error('Error exporting CSV:', error);
    }
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
        <p>Loading dashboard...</p>
      </div>
    );
  }

  return (
    <div className="app">
      <header className="header">
        <h1>System Monitor Dashboard</h1>
        <p>Real-time monitoring of system security and configuration</p>
      </header>

      <div className="stats-section">
        <div className="stats-grid">
          <div className="stat-card">
            <div className="stat-value">{stats.total_machines || 0}</div>
            <div className="stat-label">Total Machines</div>
          </div>
          <div className="stat-card healthy">
            <div className="stat-value">{stats.healthy_machines || 0}</div>
            <div className="stat-label">Healthy</div>
          </div>
          <div className="stat-card issues">
            <div className="stat-value">{stats.machines_with_issues || 0}</div>
            <div className="stat-label">With Issues</div>
          </div>
          <div className="stat-card">
            <div className="stat-value">
              {Object.keys(stats.os_distribution || {}).length}
            </div>
            <div className="stat-label">OS Types</div>
          </div>
        </div>
      </div>

      <div className="controls-section">
        <div className="filters">
          <select 
            value={filters.os} 
            onChange={(e) => setFilters({...filters, os: e.target.value})}
          >
            <option value="">All Operating Systems</option>
            <option value="Darwin">macOS</option>
            <option value="Windows">Windows</option>
            <option value="Linux">Linux</option>
          </select>
          
          <select 
            value={filters.status} 
            onChange={(e) => setFilters({...filters, status: e.target.value})}
          >
            <option value="">All Statuses</option>
            <option value="healthy">Healthy Only</option>
            <option value="issues">With Issues Only</option>
          </select>
        </div>
        
        <button className="export-btn" onClick={exportToCsv}>
          Export CSV
        </button>
      </div>

      <div className="machines-section">
        <div className="table-container">
          <table className="machines-table">
            <thead>
              <tr>
                <th onClick={() => handleSort('hostname')} className="sortable">
                  Machine <span className="sort-arrow">↕</span>
                </th>
                <th onClick={() => handleSort('system_type')} className="sortable">
                  OS <span className="sort-arrow">↕</span>
                </th>
                <th>Disk Encryption</th>
                <th>OS Updates</th>
                <th>Antivirus</th>
                <th>Sleep Settings</th>
                <th onClick={() => handleSort('issues')} className="sortable">
                  Issues <span className="sort-arrow">↕</span>
                </th>
                <th onClick={() => handleSort('last_seen')} className="sortable">
                  Last Seen <span className="sort-arrow">↕</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {sortedMachines.map((machine) => (
                <tr key={machine.machine_id} className={machine.issues.length > 0 ? 'has-issues' : ''}>
                  <td>
                    <div className="machine-info">
                      <div className="machine-name">{machine.hostname}</div>
                      <div className="machine-id">{machine.machine_id.substring(0, 8)}...</div>
                    </div>
                  </td>
                  <td>
                    <span className="os-badge">{machine.system_type}</span>
                  </td>
                  <td>
                    <span className={getStatusBadge(machine.disk_encryption)}>
                      {machine.disk_encryption}
                    </span>
                  </td>
                  <td>
                    <span className={getStatusBadge(machine.os_updates)}>
                      {machine.os_updates === 'updates_available' ? 'Updates Available' : 'Current'}
                    </span>
                  </td>
                  <td>
                    <span className={getStatusBadge(machine.antivirus)}>
                      {machine.antivirus}
                    </span>
                  </td>
                  <td>
                    <span className={machine.sleep_settings?.toString().startsWith('warning_') ? 'badge badge-warning' : 'badge badge-success'}>
                      {machine.sleep_settings?.toString().startsWith('warning_') 
                        ? `${machine.sleep_settings.split('_')[1]}min` 
                        : machine.sleep_settings}
                    </span>
                  </td>
                  <td>
                    {machine.issues.length > 0 ? (
                      <div className="issues-list">
                        {machine.issues.map((issue, index) => (
                          <div key={index} className="issue-item">{issue}</div>
                        ))}
                      </div>
                    ) : (
                      <span className="badge badge-success">None</span>
                    )}
                  </td>
                  <td>
                    <div className="last-seen">
                      <span className={`status-dot ${getLastSeenStatus(machine.last_seen)}`}></span>
                      {formatTimestamp(machine.last_check)}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {sortedMachines.length === 0 && (
        <div className="no-data">
          <p>No machines found matching the current filters.</p>
        </div>
      )}
    </div>
  );
};

export default App;