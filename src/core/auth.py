import json
import os
import hashlib

class AuthManager:
    def __init__(self):
        self.users_file = 'data/users.json'
        self.load_users()

    def load_users(self):
        if os.path.exists(self.users_file):
            with open(self.users_file, 'r') as f:
                self.users = json.load(f)
        else:
            self.users = []
            self.save_users()

    def save_users(self):
        with open(self.users_file, 'w') as f:
            json.dump(self.users, f, indent=4)

    def hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()

    def add_user(self, username, password, role):
        if any(u['username'] == username for u in self.users):
            raise ValueError("Username already exists")
        self.users.append({
            'username': username,
            'password': self.hash_password(password),
            'role': role
        })
        self.save_users()

    def authenticate(self, username, password):
        for user in self.users:
            if user['username'] == username and user['password'] == self.hash_password(password):
                return user['role']
        return None

    def get_all_users(self):
        return self.users.copy()

    def get_user(self, username):
        for user in self.users:
            if user['username'] == username:
                return user.copy()
        return None

    def update_user(self, username, new_username=None, new_password=None, new_role=None):
        for user in self.users:
            if user['username'] == username:
                if new_username:
                    user['username'] = new_username
                if new_password:
                    user['password'] = self.hash_password(new_password)
                if new_role:
                    user['role'] = new_role
                self.save_users()
                return True
        return False

    def delete_user(self, username):
        for i, user in enumerate(self.users):
            if user['username'] == username:
                del self.users[i]
                self.save_users()
                return True
        return False