import os
import sys
import time
import json
import hashlib
import platform
import subprocess
import threading
import requests
from pathlib import Path
import configparser
const api_endpoint = "http://localhost:5000/api/updates"
class SystemMonitor:
    def __init__(self, api_endpoint=api_endpoint):
        self.api_endpoint = api_endpoint
        self.last_state_hash = None
        self.check_interval = 900  # 15 minutes
        
    def get_disk_encryption_status(self):
        system = platform.system()
        try:
            if system == "Darwin":
                result = subprocess.run(["fdesetup", "status"], capture_output=True, text=True, timeout=10)
                return "enabled" if "FileVault is On" in result.stdout else "disabled"
            elif system == "Windows":
                result = subprocess.run(["manage-bde", "-status", "C:"], capture_output=True, text=True, timeout=10, shell=True)
                return "enabled" if "Protection On" in result.stdout else "disabled"
            elif system == "Linux":
                # Check for LUKS encryption
                result = subprocess.run(["lsblk", "-f"], capture_output=True, text=True, timeout=10)
                return "enabled" if "crypto_LUKS" in result.stdout else "disabled"
        except:
            return "unknown"
    
    def get_os_update_status(self):
        system = platform.system()
        try:
            if system == "Darwin":
                result = subprocess.run(["softwareupdate", "-l"], capture_output=True, text=True, timeout=30)
                return "current" if "No new software available" in result.stdout else "updates_available"
            elif system == "Windows":
                result = subprocess.run(["powershell", "Get-WUList"], capture_output=True, text=True, timeout=30, shell=True)
                return "current" if not result.stdout.strip() else "updates_available"
            elif system == "Linux":
                if os.path.exists("/usr/bin/apt"):
                    result = subprocess.run(["apt", "list", "--upgradable"], capture_output=True, text=True, timeout=30)
                    return "current" if "Listing..." in result.stdout and len(result.stdout.split('\n')) <= 2 else "updates_available"
                elif os.path.exists("/usr/bin/yum"):
                    result = subprocess.run(["yum", "check-update"], capture_output=True, text=True, timeout=30)
                    return "current" if result.returncode == 0 else "updates_available"
        except:
            return "unknown"
    
    def get_antivirus_status(self):
        system = platform.system()
        try:
            if system == "Darwin":
                result = subprocess.run(["ps", "aux"], capture_output=True, text=True, timeout=10)
                av_processes = ["CrowdStrike", "SentinelOne", "Bitdefender", "Norton", "McAfee"]
                for av in av_processes:
                    if av.lower() in result.stdout.lower():
                        return "active"
                return "none_detected"
            elif system == "Windows":
                result = subprocess.run(["powershell", "Get-MpComputerStatus"], capture_output=True, text=True, timeout=15, shell=True)
                return "active" if "True" in result.stdout else "inactive"
            elif system == "Linux":
                av_services = ["clamav-daemon", "clamonacc", "rtkdsm"]
                for service in av_services:
                    result = subprocess.run(["systemctl", "is-active", service], capture_output=True, text=True, timeout=5)
                    if "active" in result.stdout:
                        return "active"
                return "none_detected"
        except:
            return "unknown"
    
    def get_sleep_settings(self):
        system = platform.system()
        try:
            if system == "Darwin":
                result = subprocess.run(["pmset", "-g"], capture_output=True, text=True, timeout=10)
                for line in result.stdout.split('\n'):
                    if 'displaysleep' in line:
                        minutes = int(line.split()[1])
                        return minutes if minutes <= 10 else f"warning_{minutes}"
            elif system == "Windows":
                result = subprocess.run(["powercfg", "/query", "SCHEME_CURRENT", "SUB_VIDEO", "VIDEOIDLE"], 
                                      capture_output=True, text=True, timeout=10, shell=True)
                for line in result.stdout.split('\n'):
                    if 'Current AC Power Setting Index:' in line:
                        seconds = int(line.split(':')[1].strip(), 16)
                        minutes = seconds // 60
                        return minutes if minutes <= 10 else f"warning_{minutes}"
                    
            # For Linux systems
            elif system == "Linux":
                kscreenlocker = os.path.expanduser("~/.config/kscreenlockerrc")
                config = configparser.ConfigParser()
                config.read(kscreenlocker)
                try:
                    timeout = config.getint('Daemon', 'Timeout')
                    # print(f"Screen lock timeout: {timeout} minutes")
                    return timeout
                except Exception as e:
                    # print("Could not read screen lock timeout:", e)
                    return None
        except:
            return "unknown"
    
    def get_current_state(self):
        return {
            "timestamp": int(time.time()),
            "system": platform.system(),
            "disk_encryption": self.get_disk_encryption_status(),
            "os_updates": self.get_os_update_status(),
            "antivirus": self.get_antivirus_status(),
            "sleep_settings": self.get_sleep_settings()
        }
  
    
    def calculate_state_hash(self, state):
        state_str = json.dumps(state, sort_keys=True)
        return hashlib.md5(state_str.encode()).hexdigest()
    
    def send_update(self, state):
        try:
            response = requests.post(self.api_endpoint, json=state, timeout=30)
            print(f"Update sent: {response.status_code}")
        except Exception as e:
            print(f"Failed to send update: {e}")
    
    def check_and_report(self):
        current_state = self.get_current_state()
        current_hash = self.calculate_state_hash(current_state)
        
        if current_hash != self.last_state_hash:
            print(f"State changed: {json.dumps(current_state, indent=2)}")
            self.send_update(current_state)
            self.last_state_hash = current_hash
        else:
            print("No changes detected")
    
    def run_daemon(self):
        print(f"Starting system monitor daemon (checking every {self.check_interval//60} minutes)")
        while True:
            try:
                self.check_and_report()
                time.sleep(self.check_interval)
            except KeyboardInterrupt:
                print("Daemon stopped")
                break
            except Exception as e:
                print(f"Error in daemon loop: {e}")
                time.sleep(60)

if __name__ == "__main__":
    monitor = SystemMonitor()
    monitor.run_daemon()