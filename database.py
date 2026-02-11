import json
import os
from typing import Dict, List, Set, Optional

class Database:
    def __init__(self, filename='bot_data.json'):
        self.filename = filename
        self.data = self.load()
    
    def load(self):
        if os.path.exists(self.filename):
            with open(self.filename, 'r') as f:
                return json.load(f)
        return {
            'users': {},
            'prices': {}
        }
    
    def save(self):
        with open(self.filename, 'w') as f:
            json.dump(self.data, f, indent=2)
    
    def get_user(self, user_id: str):
        if user_id not in self.data['users']:
            self.data['users'][user_id] = {
                'active_pairs': [],
                'all_pairs': [],
                'interval': 300,
                'change_percent': 5.0,
                'last_prices': {}
            }
        return self.data['users'][user_id]
    
    def add_pair(self, user_id: str, pair: str):
        user = self.get_user(user_id)
        if pair not in user['all_pairs']:
            user['all_pairs'].append(pair)
        if pair not in user['active_pairs']:
            user['active_pairs'].append(pair)
        self.save()
    
    def remove_pair(self, user_id: str, pair: str):
        user = self.get_user(user_id)
        if pair in user['all_pairs']:
            user['all_pairs'].remove(pair)
        if pair in user['active_pairs']:
            user['active_pairs'].remove(pair)
        if pair in user['last_prices']:
            del user['last_prices'][pair]
        self.save()
    
    def toggle_pair(self, user_id: str, pair: str):
        user = self.get_user(user_id)
        if pair in user['active_pairs']:
            user['active_pairs'].remove(pair)
        else:
            if pair in user['all_pairs']:
                user['active_pairs'].append(pair)
        self.save()
    
    def set_interval(self, user_id: str, interval: int):
        user = self.get_user(user_id)
        user['interval'] = interval
        self.save()
    
    def set_change_percent(self, user_id: str, percent: float):
        user = self.get_user(user_id)
        user['change_percent'] = percent
        self.save()
    
    def update_price(self, pair: str, price: float):
        if 'prices' not in self.data:
            self.data['prices'] = {}
        self.data['prices'][pair] = price
        self.save()
    
    def get_price(self, pair: str):
        return self.data['prices'].get(pair)
    
    def get_user_last_price(self, user_id: str, pair: str):
        user = self.get_user(user_id)
        return user['last_prices'].get(pair)
    
    def update_user_last_price(self, user_id: str, pair: str, price: float):
        user = self.get_user(user_id)
        user['last_prices'][pair] = price
        self.save()