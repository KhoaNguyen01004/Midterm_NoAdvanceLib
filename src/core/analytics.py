from collections import defaultdict
from matplotlib.figure import Figure
from datetime import datetime, timedelta


class Analytics:
    def __init__(self, inventory):
        self.inventory = inventory

    # ---------------- Internal ----------------

    def _date_only(self, date_str):
        return date_str.split(" ")[0]  # YYYY-MM-DD

    # ---------------- Charts ----------------

    def plot_daily_sales(self):
        sales = self.inventory.sales
        daily_count = defaultdict(int)

        for sale in sales:
            date = self._date_only(sale["date"])
            daily_count[date] += sale["amount"]

        # Subtract refunds
        for refund in self.inventory.refunds:
            date = self._date_only(refund["date"])
            daily_count[date] -= sum(item['amount'] for item in refund['items'])

        if not daily_count:
            return None

        dates = sorted(daily_count.keys(), key=lambda x: datetime.strptime(x, '%Y-%m-%d'))
        quantities = [daily_count[d] for d in dates]

        fig = Figure(figsize=(6, 4))
        ax = fig.add_subplot(111)
        ax.bar(dates, quantities, color="#3498db")
        ax.set_title("Daily Net Items Sold")
        ax.set_xlabel("Date")
        ax.set_ylabel("Quantity")
        fig.autofmt_xdate()  # Better than manual rotation

        fig.tight_layout()
        return fig

    def plot_sales_trend(self):
        sales = self.inventory.sales
        daily_revenue = defaultdict(float)

        for sale in sales:
            date = self._date_only(sale["date"])
            daily_revenue[date] += sale["total"]

        # Subtract refunds
        for refund in self.inventory.refunds:
            date = self._date_only(refund["date"])
            daily_revenue[date] -= refund["total"]

        if not daily_revenue:
            return None

        dates = sorted(daily_revenue.keys(), key=lambda x: datetime.strptime(x, '%Y-%m-%d'))
        revenue = [daily_revenue[d] for d in dates]

        fig = Figure(figsize=(6, 4))
        ax = fig.add_subplot(111)
        ax.plot(dates, revenue, marker="o", linestyle="-", color="#2ecc71")
        ax.set_title("Net Sales Revenue Trend")
        ax.set_xlabel("Date")
        ax.set_ylabel("Revenue (VNĐ)")
        fig.autofmt_xdate()

        fig.tight_layout()
        return fig

    def plot_profit_trend(self):
        sales = self.inventory.sales
        daily_profit = defaultdict(float)

        for sale in sales:
            date = self._date_only(sale["date"])
            
            # Use cost from sale record if available, fallback to current inventory cost
            if "cost" in sale:
                cost_per_item = sale["cost"]
            else:
                code = sale.get("code", sale.get("barcode", ""))
                item = self.inventory.get_item(code)
                cost_per_item = item[3] if item else 0
            
            profit = sale["total"] - (cost_per_item * sale["amount"])
            daily_profit[date] += profit

        # Subtract refunds (refunds reduce profit since revenue decreases, cost unchanged)
        for refund in self.inventory.refunds:
            date = self._date_only(refund["date"])
            daily_profit[date] -= refund["total"]

        if not daily_profit:
            return None

        dates = sorted(daily_profit.keys(), key=lambda x: datetime.strptime(x, '%Y-%m-%d'))
        profits = [daily_profit[d] for d in dates]

        fig = Figure(figsize=(6, 4))
        ax = fig.add_subplot(111)
        ax.plot(dates, profits, marker="o", linestyle="-", color="#e67e22")
        ax.set_title("Net Profit Trend")
        ax.set_xlabel("Date")
        ax.set_ylabel("Profit (VNĐ)")
        fig.autofmt_xdate()

        fig.tight_layout()
        return fig

    # ---------------- Insights ----------------

    def get_insights(self):
        sales = self.inventory.sales
        refunds = self.inventory.refunds

        if not sales:
            return "No sales data available."

        total_revenue = sum(s["total"] for s in sales)
        total_items = sum(s["amount"] for s in sales)
        total_cost = 0
        for s in sales:
            if "cost" in s:
                cost_per_item = s["cost"]
            else:
                code = s.get("code", s.get("barcode", ""))
                item = self.inventory.get_item(code)
                cost_per_item = item[3] if item else 0
            total_cost += cost_per_item * s["amount"]

        # Subtract refunds
        total_refund_amount = sum(r["total"] for r in refunds)
        total_refunded_items = sum(item["amount"] for r in refunds for item in r["items"])
        total_revenue -= total_refund_amount
        total_items -= total_refunded_items

        total_profit = total_revenue - total_cost

        best_items = defaultdict(int)
        for s in sales:
            code = s.get("code", s.get("barcode", ""))
            best_items[code] += s["amount"]

        # Subtract refunded items from best_items
        for r in refunds:
            for item in r["items"]:
                best_items[item["code"]] -= item["amount"]

        if best_items:
            best_seller_code = max(best_items, key=lambda k: best_items[k])
            item = self.inventory.get_item(best_seller_code)
            best_seller = item[1] if item else best_seller_code
        else:
            best_seller = "None"

        return (
            f"Total Net Revenue: {total_revenue:,.0f} VNĐ\n"
            f"Total Cost: {total_cost:,.0f} VNĐ\n"
            f"Total Net Profit: {total_profit:,.0f} VNĐ\n"
            f"Total Net Items Sold: {total_items}\n"
            f"Best Selling Product: {best_seller}"
        )

    def get_low_stock_items(self):
        low_stock = []
        for barcode, item in self.inventory.items.items():
            if item['amount'] <= item.get('low_stock_threshold', 5):
                low_stock.append({
                    'barcode': barcode,
                    'name': item['name'],
                    'stock': item['amount'],
                    'threshold': item.get('low_stock_threshold', 5)
                })
        return low_stock

    def get_expiring_soon_items(self, days=7):
        expiring = []
        now = datetime.now()
        threshold = now + timedelta(days=days)
        for barcode, item in self.inventory.items.items():
            if item['expiration_date']:
                try:
                    exp_date = datetime.strptime(item['expiration_date'], '%Y-%m-%d')
                    if now <= exp_date <= threshold:
                        expiring.append({
                            'barcode': barcode,
                            'name': item['name'],
                            'expiry_date': item['expiration_date'],
                            'days_left': (exp_date - now).days
                        })
                except ValueError:
                    pass
        return sorted(expiring, key=lambda x: x['days_left'])

    def get_expired_items(self):
        expired = []
        now = datetime.now()
        for barcode, item in self.inventory.items.items():
            if item['expiration_date']:
                try:
                    exp_date = datetime.strptime(item['expiration_date'], '%Y-%m-%d')
                    if exp_date < now:
                        expired.append({
                            'barcode': barcode,
                            'name': item['name'],
                            'expiry_date': item['expiration_date']
                        })
                except ValueError:
                    pass
        return expired

    def get_popular_items(self, limit=10):
        sales_count = defaultdict(int)
        for sale in self.inventory.sales:
            sales_count[sale['name']] += sale['amount']
        return sorted(sales_count.items(), key=lambda x: x[1], reverse=True)[:limit]

    def get_recently_sold_items(self, days=7):
        cutoff = datetime.now() - timedelta(days=days)
        recent_sales = set()
        for sale in self.inventory.sales:
            sale_date = datetime.strptime(sale['date'], '%Y-%m-%d %H:%M:%S')
            if sale_date >= cutoff:
                recent_sales.add(sale['name'])
        return list(recent_sales)
