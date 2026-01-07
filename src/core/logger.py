import json
import os
from datetime import datetime

class Logger:
    def __init__(self):
        self.log_file = 'data/activity_log.json'
        self.load_logs()

    def load_logs(self):
        if os.path.exists(self.log_file):
            with open(self.log_file, 'r') as f:
                self.logs = json.load(f)
        else:
            self.logs = []

    def save_logs(self):
        with open(self.log_file, 'w') as f:
            json.dump(self.logs, f, indent=4)

    def log(self, action, details='', user='system'):
        entry = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'user': user,
            'action': action,
            'details': details
        }
        self.logs.append(entry)
        # Keep only last 1000 entries
        if len(self.logs) > 1000:
            self.logs = self.logs[-1000:]
        self.save_logs()

    def get_recent_logs(self, limit=50):
        return self.logs[-limit:]

    def export_logs(self, path):
        with open(path, 'w') as f:
            json.dump(self.logs, f, indent=4)

    def get_logs_by_date_range(self, start_date, end_date):
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        return [log for log in self.logs if start <= datetime.strptime(log['timestamp'][:10], '%Y-%m-%d') <= end]
