import json
import os
from datetime import datetime

class Settings:
    def __init__(self):
        self.settings_file = 'data/settings.json'
        self.load_settings()

    def load_settings(self):
        if os.path.exists(self.settings_file):
            with open(self.settings_file, 'r') as f:
                self.data = json.load(f)
        else:
            self.data = self.get_defaults()
            self.save_settings()

    def save_settings(self):
        with open(self.settings_file, 'w') as f:
            json.dump(self.data, f, indent=4)

    def get_defaults(self):
        return {
            'currency': 'VNĐ',
            'expiry_warning_days': 7,
            'low_stock_default': 5,
            'backup_reminder_days': 7,
            'last_backup': None,
            'receipt_header': 'INVENTORY SYSTEM',
            'receipt_footer': 'Thank you for your business!',
            'read_only_mode': False,
            'admin_code': '1412'
        }

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        self.save_settings()

    def update_backup_time(self):
        self.data['last_backup'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.save_settings()

    def should_remind_backup(self):
        if not self.data.get('last_backup'):
            return True
        last_backup = datetime.strptime(self.data['last_backup'], '%Y-%m-%d %H:%M:%S')
        days_since = (datetime.now() - last_backup).days
        return days_since >= self.data.get('backup_reminder_days', 7)
