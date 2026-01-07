import json
import os
from datetime import datetime, timedelta

class Inventory:
    def __init__(self):
        self.items_file = 'data/items.json'
        self.sales_file = 'data/sales.json'
        self.orders_file = 'data/orders.json'
        self.stock_history_file = 'data/stock_history.json'
        self.price_history_file = 'data/price_history.json'
        self.load_data()

    def load_data(self):
        if os.path.exists(self.items_file):
            with open(self.items_file, 'r') as f:
                self.items = json.load(f)
        else:
            self.items = {}

        if os.path.exists(self.sales_file):
            with open(self.sales_file, 'r') as f:
                self.sales = json.load(f)
        else:
            self.sales = []

        if os.path.exists(self.orders_file):
            with open(self.orders_file, 'r') as f:
                self.orders = json.load(f)
        else:
            self.orders = []

        # Ensure orders have status and refunded fields
        for order in self.orders:
            if 'status' not in order:
                order['status'] = 'completed'
            for item in order['items']:
                if 'refunded' not in item:
                    item['refunded'] = 0

        if os.path.exists(self.stock_history_file):
            with open(self.stock_history_file, 'r') as f:
                self.stock_history = json.load(f)
        else:
            self.stock_history = {}

        if os.path.exists(self.price_history_file):
            with open(self.price_history_file, 'r') as f:
                self.price_history = json.load(f)
        else:
            self.price_history = {}

        if os.path.exists('data/refunds.json'):
            with open('data/refunds.json', 'r') as f:
                self.refunds = json.load(f)
        else:
            self.refunds = []
        self.refunds_file = 'data/refunds.json'

    def save_data(self):
        with open(self.items_file, 'w') as f:
            json.dump(self.items, f, indent=4)
        with open(self.sales_file, 'w') as f:
            json.dump(self.sales, f, indent=4)
        with open(self.orders_file, 'w') as f:
            json.dump(self.orders, f, indent=4)
        with open(self.stock_history_file, 'w') as f:
            json.dump(self.stock_history, f, indent=4)
        with open(self.price_history_file, 'w') as f:
            json.dump(self.price_history, f, indent=4)
        with open(self.refunds_file, 'w') as f:
            json.dump(self.refunds, f, indent=4)

    def add_item(self, code, name, amount, cost, selling_price, manufactured_date, expiration_date, category='General', unit='pcs', low_stock_threshold=5):
        # Validate inputs
        if not code or not name:
            raise ValueError("Code and name are required")
        if amount < 0 or cost < 0 or selling_price < 0:
            raise ValueError("Amounts and prices must be non-negative")
        if code in self.items:
            raise ValueError("Code already exists")

        # Check for valid dates
        try:
            datetime.strptime(manufactured_date, '%Y-%m-%d')
            if expiration_date:
                datetime.strptime(expiration_date, '%Y-%m-%d')
        except ValueError:
            raise ValueError("Invalid date format. Use YYYY-MM-DD")

        self.items[code] = {
            'name': name,
            'amount': amount,
            'cost': cost,
            'selling_price': selling_price,
            'manufactured_date': manufactured_date,
            'expiration_date': expiration_date,
            'category': category,
            'unit': unit,
            'low_stock_threshold': low_stock_threshold
        }

        # Initialize history
        if code not in self.stock_history:
            self.stock_history[code] = []
        self.stock_history[code].append({
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'action': 'initial_stock',
            'amount': amount,
            'reason': 'Item added'
        })

        if code not in self.price_history:
            self.price_history[code] = []
        self.price_history[code].append({
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'price': selling_price
        })

        self.save_data()

    def sell_item(self, code, amount):
        if code in self.items and self.items[code]['amount'] >= amount:
            self.items[code]['amount'] -= amount
            total = amount * self.items[code]['selling_price']
            sale = {
                'code': code,
                'name': self.items[code]['name'],
                'amount': amount,
                'cost': self.items[code]['cost'],
                'total': total,
                'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            self.sales.append(sale)
            self.save_data()
            return True
        return False

    def sell_batch(self, items_to_sell):
        """
        items_to_sell: List of tuples (code, amount)
        Returns: (success, result) - result is order_id if success, else list of errors
        """
        errors = []
        sales_to_add = []

        # First pass: validate all
        for code, amount in items_to_sell:
            if code not in self.items:
                errors.append(f"Item {code} not found")
                continue
            if self.items[code]['amount'] < amount:
                errors.append(f"Insufficient stock for {self.items[code]['name']} (Avail: {self.items[code]['amount']})")
                continue

            total = amount * self.items[code]['selling_price']
            sale = {
                'code': code,
                'name': self.items[code]['name'],
                'amount': amount,
                'cost': self.items[code]['cost'],
                'total': total,
                'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            sales_to_add.append((code, amount, sale))

        if errors:
            return False, errors

        # Backup current state for atomicity
        backup_items = json.dumps(self.items)
        backup_sales = json.dumps(self.sales)
        backup_orders = json.dumps(self.orders)

        try:
            # Second pass: apply
            order_id = datetime.now().strftime('%Y%m%d%H%M%S')
            order_items = []
            total_order_val = 0

            for code, amount, sale in sales_to_add:
                self.items[code]['amount'] -= amount
                self.sales.append(sale)
                order_items.append({
                    'code': code,
                    'name': sale['name'],
                    'amount': amount,
                    'price': self.items[code]['selling_price'],
                    'total': sale['total']
                })
                total_order_val += sale['total']

            new_order = {
                'order_id': order_id,
                'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'items': order_items,
                'total': total_order_val
            }
            self.orders.append(new_order)

            self.save_data()
            return True, order_id
        except Exception as e:
            # Restore on failure
            self.items = json.loads(backup_items)
            self.sales = json.loads(backup_sales)
            self.orders = json.loads(backup_orders)
            return False, [f"Transaction failed: {str(e)}"]

    def refund_batch(self, order_id, items_to_refund):
        """
        items_to_refund: List of tuples (code, amount)
        Returns: (success, result) - result is refund_id if success, else list of errors
        """
        order = next((o for o in self.orders if o['order_id'] == order_id), None)
        if not order:
            return False, ["Order not found"]

        if order.get('status', 'completed') == 'refunded':
            return False, ["Order already fully refunded"]

        errors = []
        refunds_to_process = []

        # First pass: validate all
        for code, amount in items_to_refund:
            if code not in self.items:
                errors.append(f"Item {code} not found")
                continue
            if amount <= 0:
                errors.append(f"Invalid refund amount for {code}: {amount}")
                continue

            # Find item in order
            item = next((i for i in order['items'] if i.get('code') == code or i.get('barcode') == code), None)
            if not item:
                errors.append(f"Item {code} not found in order")
                continue
            if item['refunded'] + amount > item['amount']:
                errors.append(f"Refund amount exceeds remaining for {code}: max {item['amount'] - item['refunded']}")
                continue

            refunds_to_process.append((item, code, amount))

        if errors:
            return False, errors

        # Backup current state for atomicity
        backup_items = json.dumps(self.items)
        backup_orders = json.dumps(self.orders)

        try:
            # Second pass: apply
            refund_id = datetime.now().strftime('%Y%m%d%H%M%S')
            total_refund_val = 0

            for item, code, amount in refunds_to_process:
                # Increase stock
                self.items[code]['amount'] += amount
                item['refunded'] += amount
                total_refund_val += amount * self.items[code]['selling_price']

            refund_record = {
                'refund_id': refund_id,
                'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'order_id': order_id,
                'items': [{'code': code, 'amount': amount, 'total': amount * self.items[code]['selling_price']} for item, code, amount in refunds_to_process],
                'total': total_refund_val
            }
            # Store refunds in a new file or list
            self.refunds.append(refund_record)

            # Check if fully refunded
            if all(i['refunded'] >= i['amount'] for i in order['items']):
                order['status'] = 'refunded'

            # Save
            self.save_data()
            with open(self.refunds_file, 'w') as f:
                json.dump(self.refunds, f, indent=4)

            return True, refund_id
        except Exception as e:
            # Restore on failure
            self.items = json.loads(backup_items)
            self.orders = json.loads(backup_orders)
            return False, [f"Transaction failed: {str(e)}"]

    def get_all_orders(self):
        return self.orders

    def get_order(self, order_id):
        for order in self.orders:
            if order['order_id'] == order_id:
                return order
        return None

    def get_item(self, code):
        if code in self.items:
            item = self.items[code]
            return (code, item['name'], item['amount'], item['cost'], item['selling_price'], item['manufactured_date'], item['expiration_date'], item['category'], item['unit'], item['low_stock_threshold'])
        return None

    def get_all_items(self):
        return [(code, item['name'], item['amount'], item['cost'], item['selling_price'], item['manufactured_date'], item['expiration_date'], item['category'], item['unit'], item['low_stock_threshold']) for code, item in self.items.items()]

    def get_daily_sales(self, date):
        return [sale for sale in self.sales if sale['date'].startswith(date)]

    def get_today_summary(self):
        today = datetime.now().strftime('%Y-%m-%d')
        today_sales = self.get_daily_sales(today)
        total_revenue = sum(s['total'] for s in today_sales)
        items_sold = sum(s['amount'] for s in today_sales)

        # Subtract today's refunds
        today_refunds = [r for r in self.refunds if r['date'].startswith(today)]
        total_refund_amount = sum(r['total'] for r in today_refunds)
        refunded_items = sum(item['amount'] for r in today_refunds for item in r['items'])
        total_revenue -= total_refund_amount
        items_sold -= refunded_items

        return total_revenue, items_sold

    def update_item(self, code, name, amount, cost, selling_price, manufactured_date, expiration_date, category='General', unit='pcs', low_stock_threshold=5):
        # Validate inputs
        if not code or not name:
            raise ValueError("Code and name are required")
        if amount < 0 or cost < 0 or selling_price < 0:
            raise ValueError("Amounts and prices must be non-negative")
        if code not in self.items:
            raise ValueError("Item does not exist")

        # Check for valid dates
        try:
            datetime.strptime(manufactured_date, '%Y-%m-%d')
            if expiration_date:
                datetime.strptime(expiration_date, '%Y-%m-%d')
        except ValueError:
            raise ValueError("Invalid date format. Use YYYY-MM-DD")

        old_price = self.items[code]['selling_price']
        old_amount = self.items[code]['amount']

        self.items[code] = {
            'name': name,
            'amount': amount,
            'cost': cost,
            'selling_price': selling_price,
            'manufactured_date': manufactured_date,
            'expiration_date': expiration_date,
            'category': category,
            'unit': unit,
            'low_stock_threshold': low_stock_threshold
        }

        # Update history if price changed
        if selling_price != old_price:
            self.price_history[code].append({
                'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'price': selling_price
            })

        # Update stock history if amount changed
        if amount != old_amount:
            self.stock_history[code].append({
                'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'action': 'manual_update',
                'amount': amount,
                'reason': 'Item updated'
            })

        self.save_data()

    def delete_item(self, code):
        if code in self.items:
            del self.items[code]
            self.save_data()
            return True
        return False
