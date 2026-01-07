import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from tkcalendar import DateEntry
import cv2
from PIL import Image, ImageTk
import numpy as np
import locale
import csv
import winsound
import os
import tempfile
from datetime import datetime
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import time

# Logic Modules
from src.readers.barcode_reader import BarcodeReader
from src.readers.camera import Camera
from src.readers.qr_reader import QRReader
from src.core.inventory import Inventory
from src.core.analytics import Analytics
from src.core.settings import Settings
from src.core.logger import Logger
from src.core.auth import AuthManager

try:
    locale.setlocale(locale.LC_ALL, 'vi_VN')
except:
    locale.setlocale(locale.LC_ALL, '')


# ================= HELPERS =================

class ScrollableFrame(tk.Frame):
    def __init__(self, container, width=None, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        if width is not None:
            self.configure(width=width)
        canvas_kwargs = {"bg": kwargs.get("bg", "white"), "highlightthickness": 0}
        self.canvas = tk.Canvas(self, **canvas_kwargs)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg=kwargs.get("bg", "white"))

        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")

        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width))
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.scrollbar.pack(side="left", fill="y")
        self.canvas.pack(side="right", fill="both", expand=True)

        self.canvas.bind('<Enter>', self._bind_mousewheel)
        self.canvas.bind('<Leave>', self._unbind_mousewheel)

    def _bind_mousewheel(self, event):
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_mousewheel(self, event):
        self.canvas.unbind_all("<MouseWheel>")

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")


# ================= CHILD WINDOWS =================
# Defined first to ensure GUI class can reference them

class AnalyticsWindow:
    def __init__(self, parent, analytics):
        self.analytics = analytics
        self.window = tk.Toplevel(parent)
        self.window.title("Business Analytics")
        
        # Dynamic Geometry
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        ww = min(850, int(sw * 0.8))
        wh = min(650, int(sh * 0.8))
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        self.window.geometry(f"{ww}x{wh}+{x}+{y}")
        self.window.update_idletasks()
        self.window.minsize(ww, wh)

        self.current_view = "daily"

        self.plot_frame = tk.Frame(self.window, bg="white")
        self.plot_frame.pack(fill=tk.BOTH, expand=True)

        nav = tk.Frame(self.window, bg="#2c3e50")
        nav.pack(fill=tk.X)

        btns = [
            ("Daily Sales", self.show_daily),
            ("Sales Trend", self.show_trend),
            ("Profit Analysis", self.show_profit),
            ("Get Insights", self.show_insights),
            ("Refresh", self.refresh)
        ]

        for text, cmd in btns:
            bg_color = "#34495e" if text != "Refresh" else "#27ae60"
            tk.Button(nav, text=text, command=cmd, bg=bg_color, fg="white",
                      relief=tk.FLAT, padx=15, pady=8, width=12, font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, pady=8, padx=5)
        
        self.show_daily()

    def _display(self, fig):
        for w in self.plot_frame.winfo_children():
            w.destroy()
        if fig:
            canvas = FigureCanvasTkAgg(fig, master=self.plot_frame)
            canvas.draw()
            canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        else:
            tk.Label(self.plot_frame, text="No data available for this chart", bg="white").pack(expand=True)

    def show_daily(self):
        self.current_view = "daily"
        self._display(self.analytics.plot_daily_sales())

    def show_trend(self):
        self.current_view = "trend"
        self._display(self.analytics.plot_sales_trend())

    def show_profit(self):
        self.current_view = "profit"
        self._display(self.analytics.plot_profit_trend())

    def show_insights(self):
        insights = self.analytics.get_insights()
        # Create a custom bigger dialog for insights
        top = tk.Toplevel(self.window)
        top.title("Business Insights")
        
        sw = top.winfo_screenwidth()
        sh = top.winfo_screenheight()
        ww, wh = 500, 300
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        top.geometry(f"{ww}x{wh}+{x}+{y}")
        tk.Label(top, text="BUSINESS INSIGHTS", font=("Segoe UI", 16, "bold"), fg="#2980b9", pady=20).pack()
        tk.Label(top, text=insights, font=("Segoe UI", 12), justify=tk.LEFT, padx=30).pack(fill=tk.BOTH, expand=True)
        tk.Button(top, text="CLOSE", command=top.destroy, bg="#34495e", fg="white", font=("Segoe UI", 10, "bold"), padx=20, pady=10).pack(pady=20)

    def refresh(self):
        self.analytics.inventory.load_data()
        if self.current_view == "daily": self.show_daily()
        elif self.current_view == "trend": self.show_trend()
        elif self.current_view == "profit": self.show_profit()


class ItemsWindow:
    def __init__(self, parent, inventory, main_gui=None):
        self.inventory = inventory
        self.main_gui = main_gui
        self.window = tk.Toplevel(parent)
        self.window.title("Inventory Database")
        
        # Dynamic Geometry
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        ww = min(1000, int(sw * 0.85))
        wh = min(600, int(sh * 0.8))
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        self.window.geometry(f"{ww}x{wh}+{x}+{y}")

        # Search Bar
        search_frame = tk.Frame(self.window, pady=10)
        search_frame.pack(fill=tk.X, padx=15, pady=5)
        tk.Label(search_frame, text="SEARCH:", font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT, padx=5)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *args: self.refresh())
        tk.Entry(search_frame, textvariable=self.search_var, font=("Segoe UI", 12)).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)

        style = ttk.Style()
        style.configure("Treeview.Heading", font=("Segoe UI", 12, "bold"))
        style.configure("Treeview", font=("Segoe UI", 12), rowheight=35)

        cols = ("code", "name", "stock", "cost", "price", "exp", "category", "unit", "low_stock")

        # Treeview Frame with Scrollbar
        tree_frame = tk.Frame(self.window)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.tree = ttk.Treeview(tree_frame, columns=cols, show="headings")
        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        headings = {"code": "Code", "name": "Product Name", "stock": "Stock",
                    "cost": "Cost (VNĐ)", "price": "Price (VNĐ)", "exp": "Expiry",
                    "category": "Category", "unit": "Unit", "low_stock": "Low Stock Threshold"}

        for col, text in headings.items():
            self.tree.heading(col, text=text, command=lambda _col=col: self.sort_by(_col, False))
            self.tree.column(col, width=120)

        # Tags for coloring
        self.tree.tag_configure("low_stock", background="#ffcccc")
        self.tree.tag_configure("expired", background="#fab1a0")

        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Context Menu
        self.menu = tk.Menu(self.window, tearoff=0)
        if self.main_gui and self.main_gui.role == 'admin':
            self.menu.add_command(label="Edit / View in Main", command=self.edit_selected)
            self.menu.add_separator()
        self.menu.add_command(label="Add 10 Stock", command=lambda: self.quick_adjust(10))
        self.menu.add_command(label="Reduce 1 Stock", command=lambda: self.quick_adjust(-1))
        self.menu.add_command(label="Quick Sell 1", command=self.quick_sell)
        self.menu.add_separator()
        if self.main_gui and self.main_gui.role == 'admin':
            self.menu.add_command(label="Delete", command=self.delete_selected, foreground="red")
        
        self.tree.bind("<Button-3>", self.show_menu)
        self.tree.bind("<Double-1>", lambda e: self.edit_selected())

        btn_frame = tk.Frame(self.window, pady=10)
        btn_frame.pack(fill=tk.X, padx=15, pady=5)
        # Use grid for consistent alignment
        btn_frame.columnconfigure(0, weight=1)
        btn_frame.columnconfigure(1, weight=0)
        btn_frame.columnconfigure(2, weight=0)

        tk.Button(btn_frame, text="REFRESH", command=self.refresh, font=("Segoe UI", 14, "bold"), width=20, padx=20, pady=15).grid(row=0, column=0, sticky="w")
        tk.Button(btn_frame, text="EXPORT CSV", command=self.export_csv, bg="#3498db", fg="white", font=("Segoe UI", 14, "bold"), width=20, padx=20, pady=15).grid(row=0, column=1, padx=5)
        if self.main_gui and self.main_gui.role == 'admin':
            tk.Button(btn_frame, text="EDIT SELECTED", command=self.edit_selected, bg="#f39c12", fg="white", font=("Segoe UI", 14, "bold"), width=20, padx=20, pady=15).grid(row=0, column=2, padx=5)
            tk.Button(btn_frame, text="DELETE SELECTED", command=self.delete_selected, bg="#e74c3c", fg="white", font=("Segoe UI", 14, "bold"), width=20, padx=20, pady=15).grid(row=0, column=3, padx=5)

        self.stats_label = tk.Label(btn_frame, text="", font=("Segoe UI", 11, "bold"))
        self.stats_label.grid(row=1, column=0, columnspan=4, sticky="w", padx=20, pady=(10,0))

        self.refresh()

    def show_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.menu.post(event.x_root, event.y_root)

    def sort_by(self, col, reverse):
        l = [(self.tree.set(k, col), k) for k in self.tree.get_children('')]
        # Handle numeric sorting
        if col in ["stock", "cost", "price"]:
            l.sort(key=lambda t: float(t[0].replace(',', '')), reverse=reverse)
        else:
            l.sort(reverse=reverse)

        for index, (val, k) in enumerate(l):
            self.tree.move(k, '', index)

        self.tree.heading(col, command=lambda: self.sort_by(col, not reverse))

    def refresh(self):
        query = self.search_var.get().lower()
        for i in self.tree.get_children(): self.tree.delete(i)

        total_items = 0
        total_value = 0

        for row in self.inventory.get_all_items():
            # Barcode, Name, Qty, Cost, Price, Mfg, Exp, Category, Unit, Low Stock Threshold
            if query and query not in row[0].lower() and query not in row[1].lower():
                continue

            total_items += 1
            total_value += row[2] * row[4] # Qty * Price

            tag = ""
            if row[2] < row[9]: tag = "low_stock"
            try:
                exp_date = datetime.strptime(row[6], '%Y-%m-%d')
                if exp_date < datetime.now():
                    tag = "expired"
            except:
                pass

            exp_display = row[6] if row[6] else "N/A"
            self.tree.insert("", tk.END, values=(row[0], row[1], row[2], f"{row[3]:,.0f}", f"{row[4]:,.0f}", exp_display, row[7], row[8], row[9]), tags=(tag,))

        self.stats_label.config(text=f"Items: {total_items} | Total Value: {total_value:,.0f} VNĐ")

    def delete_selected(self):
        selected = self.tree.selection()
        if not selected: return
        code = self.tree.item(selected[0])['values'][0]
        if messagebox.askyesno("Confirm", f"Delete item {code}?"):
            if self.inventory.delete_item(str(code)):
                self.refresh()
            else:
                messagebox.showerror("Error", "Could not delete item")

    def edit_selected(self):
        selected = self.tree.selection()
        if not selected: return
        code = str(self.tree.item(selected[0])['values'][0])
        if self.main_gui:
            self.main_gui.switch_to_manage()
            self.main_gui.on_code_detected(code)
            self.window.destroy()
            messagebox.showinfo("Info", f"Item {code} loaded into main editor")
        else:
            messagebox.showwarning("Warning", "Main editor not accessible")

    def quick_adjust(self, delta):
        if self.main_gui and self.main_gui.role != 'admin':
            messagebox.showerror("Access Denied", "Only admins can alter stock levels")
            return
        selected = self.tree.selection()
        if not selected: return
        code = str(self.tree.item(selected[0])['values'][0])
        item_data = self.inventory.get_item(code)
        if item_data:
            item = list(item_data)
            item[2] = max(0, item[2] + delta)
            self.inventory.add_item(*item)
            self.refresh()
            if self.main_gui:
                self.main_gui.log_activity(f"Stock adjusted for {code}: {delta}")

    def quick_sell(self):
        selected = self.tree.selection()
        if not selected: return
        code = str(self.tree.item(selected[0])['values'][0])
        if self.inventory.sell_item(code, 1):
            self.refresh()
            if self.main_gui:
                self.main_gui.update_dashboard()
                self.main_gui.log_activity(f"Quick sell: 1x {code}")
        else:
            messagebox.showerror("Error", "Insufficient stock")

    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not path: return
        try:
            with open(path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(["Code", "Name", "Stock", "Cost", "Price", "Expiry", "Category", "Unit", "Low Stock Threshold"])
                for i in self.tree.get_children():
                    writer.writerow(self.tree.item(i)['values'])
            messagebox.showinfo("Success", f"Data exported to {path}")
        except Exception as e:
            messagebox.showerror("Error", f"Could not export data: {e}")


class RefundDialog:
    def __init__(self, parent, order):
        self.result = None
        self.window = tk.Toplevel(parent)
        self.window.title("Select Items to Refund")
        self.window.geometry("600x500")
        self.entries = {}
        main_frame = tk.Frame(self.window)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        tk.Label(main_frame, text="Select quantities to refund (enter 0 to skip):", font=("Segoe UI", 16, "bold")).pack(pady=15)
        for item in order['items']:
            frame = tk.Frame(main_frame, bg="#f0f0f0", padx=10, pady=5)
            code = item.get('code', item.get('barcode'))
            name = item['name']
            max_qty = item['amount'] - item.get('refunded', 0)
            tk.Label(frame, text=f"{name}\nCode: {code} | Max Refund: {max_qty}", font=("Segoe UI", 12), bg="#f0f0f0", anchor='w').pack(side=tk.LEFT, fill=tk.X, expand=True)
            entry = tk.Entry(frame, width=15, justify='center', font=("Segoe UI", 12))
            entry.insert(0, "0")
            entry.pack(side=tk.RIGHT, padx=10)
            self.entries[code] = (entry, max_qty)
            frame.pack(fill=tk.X, pady=8)
        btn_frame = tk.Frame(self.window)
        btn_frame.pack(fill=tk.X, padx=20, pady=20)
        tk.Button(btn_frame, text="REFUND SELECTED", command=self.ok, bg="#e74c3c", fg="white", font=("Segoe UI", 12, "bold"), pady=10, padx=20).pack(side=tk.LEFT, padx=10)
        tk.Button(btn_frame, text="CANCEL", command=self.cancel, font=("Segoe UI", 12, "bold"), pady=10, padx=20).pack(side=tk.RIGHT, padx=10)

    def ok(self):
        items = []
        for code, (entry, max_qty) in self.entries.items():
            try:
                qty = int(entry.get())
                if qty < 0:
                    raise ValueError
                if qty > max_qty:
                    messagebox.showerror("Error", f"Quantity for {code} exceeds maximum ({max_qty})")
                    return
                if qty > 0:
                    items.append((code, qty))
            except ValueError:
                messagebox.showerror("Error", f"Invalid quantity for {code}")
                return
        if not items:
            messagebox.showwarning("Warning", "No items selected for refund")
            return
        self.result = items
        self.window.destroy()

    def cancel(self):
        self.window.destroy()


class OrdersWindow:
    def __init__(self, parent, inventory, main_gui):
        self.inventory = inventory
        self.main_gui = main_gui
        self.window = tk.Toplevel(parent)
        self.window.title("Order History")
        
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        ww = min(900, int(sw * 0.8))
        wh = min(600, int(sh * 0.8))
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        self.window.geometry(f"{ww}x{wh}+{x}+{y}")

        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        main_frame = tk.Frame(self.window, bg="#f5f6fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(main_frame, text="ORDER HISTORY", font=("Segoe UI", 18, "bold"), bg="#f5f6fa", fg="#2c3e50").pack(pady=(0, 20))

        # Treeview for Orders
        cols_frame = tk.Frame(main_frame, bg="#f5f6fa")
        cols_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("ID", "Date", "Total", "Status")
        self.tree = ttk.Treeview(cols_frame, columns=columns, show="headings")
        self.tree.heading("ID", text="Order ID")
        self.tree.heading("Date", text="Date & Time")
        self.tree.heading("Total", text="Total Amount")
        self.tree.heading("Status", text="Status")

        self.tree.column("ID", width=180, anchor=tk.CENTER)
        self.tree.column("Date", width=200, anchor=tk.CENTER)
        self.tree.column("Total", width=120, anchor=tk.E)
        self.tree.column("Status", width=100, anchor=tk.CENTER)
        
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(cols_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.LEFT, fill=tk.Y)

        # Side Buttons
        btn_frame = tk.Frame(main_frame, bg="#f5f6fa", padx=10)
        btn_frame.pack(side=tk.RIGHT, fill=tk.Y)

        tk.Label(btn_frame, text="Note: Partial refunds\nallowed", bg="#f5f6fa", font=("Segoe UI", 10, "italic"), fg="#7f8c8d").pack(pady=(0,10))
        tk.Button(btn_frame, text="REFUND ORDER", command=self.refund_selected, bg="#e74c3c", fg="white", font=("Segoe UI", 10, "bold"), pady=10, width=15).pack(side=tk.LEFT, padx=5, pady=5)
        tk.Button(btn_frame, text="PRINT RECEIPT", command=self.print_selected, bg="#2980b9", fg="white", font=("Segoe UI", 10, "bold"), pady=10, width=15).pack(side=tk.LEFT, padx=5, pady=5)
        tk.Button(btn_frame, text="REFRESH", command=self.refresh, bg="#27ae60", fg="white", font=("Segoe UI", 10, "bold"), pady=10, width=15).pack(side=tk.LEFT, padx=5, pady=5)
        tk.Button(btn_frame, text="CLOSE", command=self.window.destroy, bg="#95a5a6", fg="white", font=("Segoe UI", 10, "bold"), pady=10, width=15).pack(side=tk.LEFT, padx=5, pady=5)

    def refresh(self):
        for i in self.tree.get_children():
            self.tree.delete(i)

        orders = self.inventory.get_all_orders()
        for order in reversed(orders):
            status = order.get('status', 'completed')
            self.tree.insert("", tk.END, values=(order['order_id'], order['date'], f"{order['total']:,.0f} VNĐ", status))

    def print_selected(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select an order first")
            return

        order_id = str(self.tree.item(selected[0])['values'][0])
        self.main_gui.print_receipt(order_id)

    def refund_selected(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select an order first")
            return

        order_id = str(self.tree.item(selected[0])['values'][0])
        order = self.inventory.get_order(order_id)
        if not order:
            messagebox.showerror("Error", "Order not found")
            return

        if order.get('status') == 'refunded':
            messagebox.showerror("Error", "Order already fully refunded")
            return

        # Open refund dialog
        dialog = RefundDialog(self.window, order)
        self.window.wait_window(dialog.window)
        if not dialog.result:
            return

        items_to_refund = dialog.result
        # Calculate refund amount
        refund_amount = 0
        for code, qty in items_to_refund:
            item = next((i for i in order['items'] if i.get('code') == code or i.get('barcode') == code), None)
            if item:
                refund_amount += qty * item['price']

        if not messagebox.askyesno("Confirm Refund", f"Refund selected items from order {order_id} for {refund_amount:,.0f} VNĐ?"):
            return
        if refund_amount > 1000000:
            code = simpledialog.askstring("Admin Code", "Enter admin code for large refund:", show='*')
            if code != self.main_gui.settings.get('admin_code', '1412'):
                messagebox.showerror("Invalid Code", "Incorrect admin code")
                return

        # Proceed with refund
        success, result = self.inventory.refund_batch(order_id, items_to_refund)
        if success:
            messagebox.showinfo("Success", f"Refund processed! Refund ID: {result}")
            # Log detailed refund info
            refund_details = f"Refund: Order {order_id}, {refund_amount:,.0f} VNĐ (Refund ID: {result}) - Items: " + ", ".join([f"{code}:{qty}" for code, qty in items_to_refund])
            self.main_gui.log_activity(refund_details)
            if messagebox.askyesno("Print Refund Receipt", "Would you like to print the refund receipt?"):
                self.main_gui.print_refund_receipt(result)
            self.refresh()
        else:
            error_msg = "\n".join(result)
            messagebox.showerror("Error", f"Failed to process refund:\n{error_msg}")


class DashboardWindow:
    def __init__(self, parent, inventory, analytics):
        self.inventory = inventory
        self.analytics = analytics
        self.window = tk.Toplevel(parent)
        self.window.title("Dashboard")
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        ww = min(600, int(sw * 0.5))
        wh = min(400, int(sh * 0.6))
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        self.window.geometry(f"{ww}x{wh}+{x}+{y}")
        main_frame = tk.Frame(self.window, bg="#f5f6fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        tk.Label(main_frame, text="DASHBOARD", font=("Segoe UI", 18, "bold"), bg="#f5f6fa", fg="#2980b9").pack(pady=(0, 20))
        # Today's stats
        rev, sold = self.inventory.get_today_summary()
        tk.Label(main_frame, text=f"Today's Revenue: {rev:,.0f} VNĐ", font=("Segoe UI", 16, "bold"), bg="#f5f6fa", fg="#27ae60").pack(anchor=tk.W)
        tk.Label(main_frame, text=f"Items Sold: {sold}", font=("Segoe UI", 14), bg="#f5f6fa").pack(anchor=tk.W)
        tk.Label(main_frame, text="", bg="#f5f6fa").pack(pady=10)  # spacer
        # Alerts
        low_stock = self.analytics.get_low_stock_items()
        expiring = self.analytics.get_expiring_soon_items(days=7)
        expired = self.analytics.get_expired_items()
        popular = self.analytics.get_popular_items(limit=3)
        alerts = []
        if low_stock:
            low_stock_text = ', '.join([f"{i['name']} ({i['stock']})" for i in low_stock[:3]])
            alerts.append(f"Low Stock: {low_stock_text}")
        if expiring:
            expiring_text = ', '.join([f"{i['name']} ({i['days_left']})d" for i in expiring[:3]])
            alerts.append(f"Expiring Soon: {expiring_text}")
        if expired:
            expired_text = ', '.join([i['name'] for i in expired[:3]])
            alerts.append(f"Expired: {expired_text}")
        if popular:
            popular_text = ', '.join([f"{name} ({count})" for name, count in popular])
            alerts.append(f"Popular: {popular_text}")
        if alerts:
            tk.Label(main_frame, text="Alerts:", font=("Segoe UI", 14, "bold"), bg="#f5f6fa", fg="#e74c3c").pack(anchor=tk.W, pady=(10, 5))
            for alert in alerts:
                tk.Label(main_frame, text=alert, font=("Segoe UI", 12), bg="#f5f6fa", fg="#e74c3c", wraplength=500, justify=tk.LEFT).pack(anchor=tk.W, padx=20)
        else:
            tk.Label(main_frame, text="All good!", font=("Segoe UI", 14), bg="#f5f6fa", fg="#27ae60").pack(anchor=tk.W, pady=10)


class LogsWindow:
    def __init__(self, parent, logger):
        self.logger = logger
        self.window = tk.Toplevel(parent)
        self.window.title("Activity Logs")
        
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        ww = min(900, int(sw * 0.8))
        wh = min(600, int(sh * 0.8))
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        self.window.geometry(f"{ww}x{wh}+{x}+{y}")

        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        main_frame = tk.Frame(self.window, bg="#f5f6fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(main_frame, text="ACTIVITY LOGS", font=("Segoe UI", 18, "bold"), bg="#f5f6fa", fg="#2c3e50").pack(pady=(0, 20))

        # Treeview for Logs
        cols_frame = tk.Frame(main_frame, bg="#f5f6fa")
        cols_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("Timestamp", "User", "Action", "Details")
        self.tree = ttk.Treeview(cols_frame, columns=columns, show="headings")
        self.tree.heading("Timestamp", text="Timestamp")
        self.tree.heading("User", text="User")
        self.tree.heading("Action", text="Action")
        self.tree.heading("Details", text="Details")
        
        self.tree.column("Timestamp", width=180, anchor=tk.CENTER)
        self.tree.column("User", width=100, anchor=tk.CENTER)
        self.tree.column("Action", width=100, anchor=tk.CENTER)
        self.tree.column("Details", width=400)
        
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(cols_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.LEFT, fill=tk.Y)

        # Side Buttons
        btn_frame = tk.Frame(main_frame, bg="#f5f6fa", padx=10)
        btn_frame.pack(side=tk.RIGHT, fill=tk.Y)

        tk.Button(btn_frame, text="EXPORT LOGS", command=self.export_logs, bg="#3498db", fg="white", font=("Segoe UI", 10, "bold"), pady=10, width=18).pack(pady=5)
        tk.Button(btn_frame, text="REFRESH", command=self.refresh, bg="#27ae60", fg="white", font=("Segoe UI", 10, "bold"), pady=10, width=18).pack(pady=5)
        tk.Button(btn_frame, text="CLOSE", command=self.window.destroy, bg="#95a5a6", fg="white", font=("Segoe UI", 10, "bold"), pady=10, width=18).pack(pady=10)

    def refresh(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        
        logs = self.logger.get_recent_logs(100)  # Last 100
        for log in reversed(logs):
            self.tree.insert("", tk.END, values=(log['timestamp'], log['user'], log['action'], log['details']))

    def export_logs(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if path:
            self.logger.export_logs(path)
            messagebox.showinfo("Success", f"Logs exported to {path}")


class ReceiptPreviewWindow:
    def __init__(self, parent, receipt_text, order_id):
        self.receipt_text = receipt_text
        self.order_id = order_id
        self.window = tk.Toplevel(parent)
        self.window.title(f"Receipt Preview - {order_id}")
        self.window.configure(bg="#f5f6fa")
        
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        ww, wh = 500, 650
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        self.window.geometry(f"{ww}x{wh}+{x}+{y}")
        self.window.resizable(False, False)

        # Header
        tk.Label(self.window, text="RECEIPT PREVIEW", font=("Segoe UI", 16, "bold"), bg="#f5f6fa", fg="#2980b9", pady=10).pack()

        # Receipt Content Display
        preview_frame = tk.Frame(self.window, bg="white", padx=10, pady=10, relief=tk.SOLID, borderwidth=1)
        preview_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        self.text_area = tk.Text(preview_frame, font=("Consolas", 11), bg="white", fg="black", relief=tk.FLAT)
        self.text_area.insert(tk.END, receipt_text)
        self.text_area.config(state=tk.DISABLED)
        self.text_area.pack(fill=tk.BOTH, expand=True)

        # Buttons
        btn_frame = tk.Frame(self.window, bg="#f5f6fa", pady=20)
        btn_frame.pack(fill=tk.X)

        tk.Button(btn_frame, text="PRINT TO PRINTER", command=self.print_to_printer, bg="#27ae60", fg="white", 
                  font=("Segoe UI", 11, "bold"), padx=20, pady=10, width=18).pack(side=tk.LEFT, padx=(40, 10))
        
        tk.Button(btn_frame, text="SAVE AS TXT", command=self.save_as_txt, bg="#3498db", fg="white", 
                  font=("Segoe UI", 11, "bold"), padx=20, pady=10, width=15).pack(side=tk.LEFT, padx=10)

    def print_to_printer(self):
        try:
            # Create a temporary file to print
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as f:
                f.write(self.receipt_text)
                temp_path = f.name
            
            # Use os.startfile with 'print' verb to trigger the Windows print dialog/action
            os.startfile(temp_path, "print")
            messagebox.showinfo("Success", "Sent to printer!")
        except Exception as e:
            messagebox.showerror("Error", f"Could not print: {e}")

    def save_as_txt(self):
        filename = f"Receipt_{self.order_id}.txt"
        path = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=filename, filetypes=[("Text files", "*.txt")])
        if path:
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(self.receipt_text)
                messagebox.showinfo("Success", f"Receipt saved to {path}")
            except Exception as e:
                messagebox.showerror("Error", f"Could not save receipt: {e}")


class LoginWindow:
    def __init__(self, parent):
        self.parent = parent
        self.auth = AuthManager()
        self.window = tk.Toplevel(parent)
        self.window.title("Login - Inventory Management System")
        self.window.configure(bg="#f5f6fa")

        # Center the window
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        ww, wh = 400, 300
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        self.window.geometry(f"{ww}x{wh}+{x}+{y}")
        self.window.resizable(False, False)

        # Title
        tk.Label(self.window, text="INVENTORY MANAGEMENT SYSTEM", font=("Segoe UI", 14, "bold"), bg="#f5f6fa", fg="#2980b9").pack(pady=20)

        # Username
        tk.Label(self.window, text="Username:", font=("Segoe UI", 12), bg="#f5f6fa").pack(anchor=tk.W, padx=50)
        self.username_entry = tk.Entry(self.window, font=("Segoe UI", 12), width=30)
        self.username_entry.pack(pady=5)

        # Password
        tk.Label(self.window, text="Password:", font=("Segoe UI", 12), bg="#f5f6fa").pack(anchor=tk.W, padx=50)
        self.password_entry = tk.Entry(self.window, font=("Segoe UI", 12), width=30, show="*")
        self.password_entry.pack(pady=5)

        # Login Button
        tk.Button(self.window, text="LOGIN", command=self.login, bg="#2980b9", fg="white", font=("Segoe UI", 12, "bold"), pady=10, width=20).pack(pady=20)

        # Error Label
        self.error_label = tk.Label(self.window, text="", font=("Segoe UI", 10), bg="#f5f6fa", fg="red")
        self.error_label.pack()

        # Bind Enter key
        self.window.bind("<Return>", lambda e: self.login())

    def login(self):
        username = self.username_entry.get()
        password = self.password_entry.get()
        role = self.auth.authenticate(username, password)
        if role:
            self.window.destroy()
            # Launch main GUI with user and role
            GUI(self.parent, username, role, self.auth)
        else:
            self.error_label.config(text="Invalid username or password")


class UsersWindow:
    def __init__(self, parent, auth):
        self.auth = auth
        self.parent = parent
        self.window = tk.Toplevel(parent)
        self.window.title("User Management")
        
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        ww = min(800, int(sw * 0.8))
        wh = min(600, int(sh * 0.8))
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        self.window.geometry(f"{ww}x{wh}+{x}+{y}")
        self.window.update_idletasks()
        self.window.minsize(ww, wh)

        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        main_frame = tk.Frame(self.window, bg="#f5f6fa", padx=20, pady=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(main_frame, text="USER MANAGEMENT", font=("Segoe UI", 20, "bold"), bg="#f5f6fa", fg="#2c3e50").pack(pady=(0, 20))

        style = ttk.Style()
        style.configure("Treeview.Heading", font=("Segoe UI", 12, "bold"))
        style.configure("Treeview", font=("Segoe UI", 12), rowheight=35)

        # Treeview for Users
        cols_frame = tk.Frame(main_frame, bg="#f5f6fa")
        cols_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("username", "role")
        self.tree = ttk.Treeview(cols_frame, columns=columns, show="headings")
        self.tree.heading("username", text="Username")
        self.tree.heading("role", text="Role")
        
        self.tree.column("username", width=300, anchor=tk.CENTER)
        self.tree.column("role", width=150, anchor=tk.CENTER)
        
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(cols_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.LEFT, fill=tk.Y)

        # Buttons
        btn_frame = tk.Frame(main_frame, bg="#f5f6fa", padx=10)
        btn_frame.pack(side=tk.RIGHT, fill=tk.Y)

        tk.Button(btn_frame, text="ADD USER", command=self.add_user, bg="#27ae60", fg="white", font=("Segoe UI", 14, "bold"), pady=15, padx=20).pack(side=tk.LEFT, padx=5, pady=5)
        tk.Button(btn_frame, text="EDIT USER", command=self.edit_user, bg="#f39c12", fg="white", font=("Segoe UI", 14, "bold"), pady=15, padx=20).pack(side=tk.LEFT, padx=5, pady=5)
        tk.Button(btn_frame, text="DELETE USER", command=self.delete_user, bg="#e74c3c", fg="white", font=("Segoe UI", 14, "bold"), pady=15, padx=20).pack(side=tk.LEFT, padx=5, pady=5)
        tk.Button(btn_frame, text="CHANGE ADMIN CODE", command=self.change_admin_code, bg="#9b59b6", fg="white", font=("Segoe UI", 14, "bold"), pady=15, padx=20).pack(side=tk.LEFT, padx=5, pady=5)
        tk.Button(btn_frame, text="REFRESH", command=self.refresh, bg="#3498db", fg="white", font=("Segoe UI", 14, "bold"), pady=15, padx=20).pack(side=tk.LEFT, padx=5, pady=5)

    def refresh(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        
        users = self.auth.get_all_users()
        for user in users:
            self.tree.insert("", tk.END, values=(user['username'], user['role']))

    def add_user(self):
        top = tk.Toplevel(self.window)
        top.title("Add User")
        tk.Label(top, text="Username:", font=("Segoe UI", 14), anchor='w').grid(row=0, column=0, padx=10, pady=5, sticky='w')
        username_entry = tk.Entry(top, font=("Segoe UI", 14), width=25)
        username_entry.grid(row=0, column=1, padx=10, pady=5)
        tk.Label(top, text="Password:", font=("Segoe UI", 14), anchor='w').grid(row=1, column=0, padx=10, pady=5, sticky='w')
        password_entry = tk.Entry(top, show="*", font=("Segoe UI", 14), width=25)
        password_entry.grid(row=1, column=1, padx=10, pady=5)
        tk.Label(top, text="Role:", font=("Segoe UI", 14), anchor='w').grid(row=2, column=0, padx=10, pady=5, sticky='w')
        role_var = tk.StringVar(value="employee")
        role_combo = ttk.Combobox(top, textvariable=role_var, values=["admin", "employee"], font=("Segoe UI", 14), width=22)
        role_combo.grid(row=2, column=1, padx=10, pady=5)

        def save():
            username = username_entry.get()
            password = password_entry.get()
            role = role_var.get()
            if username and password:
                try:
                    self.auth.add_user(username, password, role)
                    self.refresh()
                    top.destroy()
                except ValueError as e:
                    messagebox.showerror("Error", str(e))
            else:
                messagebox.showerror("Error", "Fill all fields")

        tk.Button(top, text="Save", command=save, font=("Segoe UI", 14, "bold")).grid(row=3, column=0, columnspan=2)

    def edit_user(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Select a user")
            return
        username = self.tree.item(selected[0])['values'][0]
        user = self.auth.get_user(username)
        if not user:
            return

        top = tk.Toplevel(self.window)
        top.title("Edit User")
        tk.Label(top, text="Username:", font=("Segoe UI", 14), anchor='w').grid(row=0, column=0, padx=10, pady=5, sticky='w')
        username_entry = tk.Entry(top, font=("Segoe UI", 14), width=25)
        username_entry.insert(0, user['username'])
        username_entry.grid(row=0, column=1, padx=10, pady=5)
        tk.Label(top, text="Password (leave blank to keep):", font=("Segoe UI", 14), anchor='w').grid(row=1, column=0, padx=10, pady=5, sticky='w')
        password_entry = tk.Entry(top, show="*", font=("Segoe UI", 14), width=25)
        password_entry.grid(row=1, column=1, padx=10, pady=5)
        tk.Label(top, text="Role:", font=("Segoe UI", 14), anchor='w').grid(row=2, column=0, padx=10, pady=5, sticky='w')
        role_var = tk.StringVar(value=user['role'])
        role_combo = ttk.Combobox(top, textvariable=role_var, values=["admin", "employee"], font=("Segoe UI", 14), width=22)
        role_combo.grid(row=2, column=1, padx=10, pady=5)

        def save():
            new_username = username_entry.get()
            new_password = password_entry.get()
            new_role = role_var.get()
            if self.auth.update_user(username, new_username=new_username if new_username != user['username'] else None, new_password=new_password if new_password else None, new_role=new_role if new_role != user['role'] else None):
                self.refresh()
                top.destroy()
            else:
                messagebox.showerror("Error", "Update failed")

        tk.Button(top, text="Save", command=save, font=("Segoe UI", 14, "bold")).grid(row=3, column=0, columnspan=2)

    def delete_user(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Select a user")
            return
        username = self.tree.item(selected[0])['values'][0]
        if messagebox.askyesno("Delete", f"Delete {username}?"):
            if self.auth.delete_user(username):
                self.refresh()
            else:
                messagebox.showerror("Error", "Delete failed")

    def change_admin_code(self):
        new_code = simpledialog.askstring("New Admin Code", "Enter new admin code:", show='*')
        if new_code:
            self.parent.settings.set('admin_code', new_code)
            messagebox.showinfo("Success", "Admin code changed")


# ================= MAIN GUI CLASS =================

class GUI:
    def __init__(self, root, username, role, auth):
        self.root = root
        self.username = username
        self.role = role
        self.auth = auth
        self.root.deiconify()  # Show the main window
        self.root.title(f"Inventory Management System - Logged in as {username} ({role})")

        # Dynamic Geometry: Try to fit 95% of screen, but no more than 1400x900, adjusted to fit content
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        ww = min(1400, int(sw * 0.95))
        wh = min(900, int(sh * 0.95))
        x = (sw - ww) // 2
        y = (sh - wh) // 2
        self.root.geometry(f"{ww}x{wh}+{x}+{y}")
        self.root.update_idletasks()

        # Initialize Logic
        self.camera = Camera()
        self.readers = {"QR": QRReader(), "Barcode": BarcodeReader()}
        self.inventory = Inventory()
        self.analytics = Analytics(self.inventory)
        self.settings = Settings()
        self.logger = Logger()

        # Style Definitions
        self.font_main = ("Segoe UI", 14)
        self.font_bold = ("Segoe UI", 14, "bold")
        self.font_header = ("Segoe UI", 18, "bold")
        self.font_code = ("Consolas", 20, "bold")
        self.font_small = ("Segoe UI", 12)

        # State
        self.mode = "Barcode"  # Default to Barcode for Student ID testing
        self.last_detected_code = ""
        self.last_scan_time = 0
        self.after_id = None
        self.cart = []
        self.last_scanned_code = ""  # For duplicate scan prevention
        self.current_mode = 'sales'

        self._setup_ui()
        self.root.update_idletasks()
        self.update_video_feed()

    def _setup_ui(self):
        """Builds the main interface without divider."""
        # Top Navigation Bar
        self.top_nav = tk.Frame(self.root, bg="#2c3e50", height=50)
        self.top_nav.pack(fill=tk.X, side=tk.TOP, pady=(0,5))

        # Dashboard in nav
        self.rev_label = tk.Label(self.top_nav, text="Today's Revenue: 0 VNĐ", bg="#2c3e50", font=("Segoe UI", 12, "bold"), fg="white")
        self.rev_label.pack(side=tk.LEFT, padx=20, pady=5)

        self.sold_label = tk.Label(self.top_nav, text="Items Sold: 0", bg="#2c3e50", font=("Segoe UI", 10), fg="white")
        self.sold_label.pack(side=tk.LEFT, padx=10, pady=5)

        # Nav buttons
        nav_btns = [("Sales", self.switch_to_sales), ("Dashboard", self.open_dashboard)]
        if self.role == 'admin':
            nav_btns.append(("Manage", self.switch_to_manage))
        nav_btns.extend([
            ("Inventory", self.open_inventory),
            ("Analytics", self.open_analytics),
            ("Orders", self.open_orders)
        ])
        if self.role == 'admin':
            nav_btns.extend([
                ("Logs", self.open_logs),
                ("Users", self.open_users)
            ])
        for text, cmd in nav_btns:
            tk.Button(self.top_nav, text=text, command=cmd, bg="#34495e", fg="white", font=("Segoe UI", 10, "bold"), pady=5, padx=10, relief=tk.FLAT).pack(side=tk.LEFT, padx=3)

        # Logout
        tk.Button(self.top_nav, text="LOGOUT", command=self.logout, bg="#e74c3c", fg="white", font=("Segoe UI", 10, "bold"), pady=5, padx=10, relief=tk.FLAT).pack(side=tk.RIGHT, padx=20)

        # Main container frame
        main_frame = tk.Frame(self.root, bg="#f5f6fa")
        main_frame.pack(fill=tk.BOTH, expand=True)
        main_frame.columnconfigure(0, weight=0)  # Left fixed
        main_frame.columnconfigure(1, weight=1)  # Right expand
        main_frame.rowconfigure(0, weight=1)

        # Left Pane: Video and Status
        left = tk.Frame(main_frame, bg="#f5f6fa", width=500)
        left.grid(row=0, column=0, sticky="ns", padx=5, pady=5)
        left.grid_propagate(False)  # Prevent resizing

        # Center content in left panel
        container = tk.Frame(left, bg="#f5f6fa")
        container.pack(expand=True, fill=tk.BOTH)

        # Standard Tkinter uses relief and borderwidth for depth
        self.video_label = tk.Label(
            container,
            bg="black",
            borderwidth=3,
            relief=tk.SUNKEN,
            height=320
        )
        self.video_label.pack(fill=tk.X, padx=5, pady=5)

        self.status_label = tk.Label(
            container,
            text="Ready to Scan",
            font=self.font_header,
            bg="#f5f6fa",
            fg="#2c3e50"
        )
        self.status_label.pack(pady=5, anchor='center')

        tk.Label(container, text="Recent Activity", bg="#f5f6fa", font=self.font_bold).pack(anchor='center', padx=10, pady=(5, 0))
        self.activity_list = tk.Listbox(container, height=12, width=55, font=self.font_main, borderwidth=1, relief=tk.SOLID)
        self.activity_list.pack(fill=tk.X, padx=10, pady=5)

        # Scanner controls in left
        tk.Label(container, text="Scanner Mode", bg="#f5f6fa", font=self.font_bold).pack(anchor='center', padx=10, pady=(10, 0))
        self.mode_btn = tk.Button(
            container,
            text=f"Mode: {self.mode}",
            command=self.toggle_mode,
            bg="#3498db",
            fg="white",
            font=self.font_bold,
            relief=tk.FLAT,
            pady=10,
            width=25
        )
        self.mode_btn.pack(fill=tk.X, padx=15, pady=5)

        tk.Label(container, text="Detected Code", bg="#f5f6fa", font=self.font_bold).pack(anchor='center', padx=10, pady=(5, 0))
        self.code_entry = tk.Entry(
            container,
            font=self.font_code,
            justify='center',
            fg="#d35400",
            insertbackground="#d35400",
            borderwidth=2,
            relief=tk.SOLID
        )
        self.code_entry.pack(fill=tk.X, padx=10, pady=5)
        self.code_entry.bind("<Return>", lambda e: self.on_code_detected(self.code_entry.get()))

        tk.Button(
            container,
            text="CLEAR / RESET",
            command=self.clear_fields,
            bg="#95a5a6",
            fg="white",
            font=self.font_bold,
            relief=tk.FLAT,
            pady=8
        ).pack(fill=tk.X, padx=10, pady=5)

        # Right Pane: Dynamic Content
        self.right_panel = ScrollableFrame(main_frame, bg="white")
        self.right_panel.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)

        # Initialize with dashboard
        self.switch_to_dashboard()

        self._bind_shortcuts()

    def toggle_exp_entry(self):
        if self.no_exp_var.get():
            self.exp_entry.config(state='disabled')
        else:
            self.exp_entry.config(state='normal')
        self.update_dashboard()

    def _fill_manage_tab(self):
        f = self.tab_add

        # Search for item
        search_frame = tk.LabelFrame(f, text="Search Item (by Code or Name)", bg="white", font=self.font_bold, padx=10, pady=5)
        search_frame.pack(fill=tk.X, padx=15, pady=5)
        self.manage_search_var = tk.StringVar()
        self.manage_search_var.trace_add("write", self._update_manage_search)
        self.manage_search_entry = tk.Entry(search_frame, textvariable=self.manage_search_var, font=self.font_main)
        self.manage_search_entry.pack(fill=tk.X, pady=2)
        self.manage_search_listbox = tk.Listbox(search_frame, height=3, font=self.font_small)
        self.manage_search_listbox.pack(fill=tk.X, pady=2)
        self.manage_search_listbox.bind("<<ListboxSelect>>", self._on_manage_search_select)

        labels = ["Name", "Stock", "Cost (VNĐ)", "Price (VNĐ)"]
        self.entries = {}
        for lab in labels:
            tk.Label(f, text=lab, bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(3, 0))
            e = tk.Entry(f, font=self.font_main)
            e.pack(fill=tk.X, padx=15, pady=2)
            self.entries[lab] = e

        tk.Label(f, text="Category", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(3, 0))
        self.category_entry = tk.Entry(f, font=self.font_main)
        self.category_entry.pack(fill=tk.X, padx=15, pady=2)

        tk.Label(f, text="Unit", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(3, 0))
        self.unit_entry = tk.Entry(f, font=self.font_main)
        self.unit_entry.pack(fill=tk.X, padx=15, pady=2)

        tk.Label(f, text="Low Stock Threshold", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(3, 0))
        self.low_stock_entry = tk.Entry(f, font=self.font_main)
        self.low_stock_entry.pack(fill=tk.X, padx=15, pady=2)

        tk.Label(f, text="Expiration Options", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(10, 0))
        self.no_exp_var = tk.BooleanVar(value=True)
        self.no_exp_check = tk.Checkbutton(f, text="No Expiration Date", variable=self.no_exp_var, command=self.toggle_exp_entry, bg="white")
        self.no_exp_check.pack(anchor=tk.W, padx=15, pady=2)

        tk.Label(f, text="Mfg Date", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(3, 0))
        self.mfg_entry = DateEntry(f, width=12, background='darkblue', foreground='white', borderwidth=2, font=self.font_main)
        self.mfg_entry.pack(fill=tk.X, padx=15, pady=2)

        tk.Label(f, text="Exp Date", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(3, 0))
        self.exp_entry = DateEntry(f, width=12, background='darkblue', foreground='white', borderwidth=2, font=self.font_main)
        self.exp_entry.pack(fill=tk.X, padx=15, pady=2)
        self.toggle_exp_entry()  # Initialize state

        # Quick stock adjustment buttons
        stock_adj_frame = tk.Frame(f, bg="white")
        stock_adj_frame.pack(fill=tk.X, padx=15, pady=5)
        tk.Button(stock_adj_frame, text="+1 Stock", command=lambda: self.adjust_stock(1), bg="#27ae60", fg="white", font=self.font_bold, width=10).pack(side=tk.LEFT, padx=5)
        tk.Button(stock_adj_frame, text="-1 Stock", command=lambda: self.adjust_stock(-1), bg="#e74c3c", fg="white", font=self.font_bold, width=10).pack(side=tk.LEFT, padx=5)

        tk.Button(f, text="SAVE CHANGES", command=self.save_item, bg="#2980b9", fg="white", font=self.font_header, pady=8).pack(pady=10, fill=tk.X, padx=15)

    def _fill_sales_tab(self):
        f = self.tab_sell

        # Manual Search
        search_frame = tk.LabelFrame(f, text="Manual Search (Name or Code)", bg="white", font=self.font_bold, padx=10, pady=5)
        search_frame.pack(fill=tk.X, padx=15, pady=5)

        self.sale_search_var = tk.StringVar()
        self.sale_search_var.trace_add("write", self._update_sale_search)
        self.sale_search_entry = tk.Entry(search_frame, textvariable=self.sale_search_var, font=self.font_main)
        self.sale_search_entry.pack(fill=tk.X, pady=2)

        self.sale_search_listbox = tk.Listbox(search_frame, height=3, font=self.font_small)
        self.sale_search_listbox.pack(fill=tk.X, pady=2)
        self.sale_search_listbox.bind("<<ListboxSelect>>", self._on_sale_search_select)

        # Product Info Display
        self.sale_info_frame = tk.LabelFrame(f, text="Scanned Item Info", bg="white", padx=10, pady=10, font=self.font_bold)
        self.sale_info_frame.pack(fill=tk.X, padx=15, pady=5)
        
        self.sale_name_var = tk.StringVar(value="Scan an item...")
        tk.Label(self.sale_info_frame, textvariable=self.sale_name_var, font=self.font_header, bg="white", fg="#2980b9").pack(anchor=tk.W)
        
        self.sale_price_var = tk.StringVar(value="Price: -")
        tk.Label(self.sale_info_frame, textvariable=self.sale_price_var, bg="white", font=self.font_main).pack(anchor=tk.W)
        
        self.sale_stock_var = tk.StringVar(value="Stock: -")
        tk.Label(self.sale_info_frame, textvariable=self.sale_stock_var, bg="white", font=self.font_main).pack(anchor=tk.W)

        tk.Label(f, text="Quantity to Sell", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(5, 2))
        self.sell_qty_entry = tk.Entry(f, font=self.font_code, justify='center')
        self.sell_qty_entry.insert(0, "1")
        self.sell_qty_entry.pack(fill=tk.X, padx=15, pady=2)
        self.sell_qty_entry.bind('<Return>', lambda e: self.add_to_cart())

        tk.Button(f, text="ADD TO CART", command=self.add_to_cart, bg="#3498db", fg="white", font=self.font_header, pady=8).pack(pady=5, fill=tk.X, padx=15)

        # Split into left and right panels
        left_panel = tk.Frame(f, bg="white")
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        right_panel = tk.Frame(f, bg="white", width=300, relief=tk.RIDGE, bd=1)
        right_panel.pack(side=tk.RIGHT, fill=tk.Y, padx=10, pady=10)
        right_panel.pack_propagate(False)

        # Left Panel: Current Cart
        tk.Label(left_panel, text="Current Cart", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(5, 2))
        
        cart_frame = tk.Frame(left_panel, bg="white")
        cart_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=5)

        columns = ("Name", "Qty", "Total")
        self.cart_tree = ttk.Treeview(cart_frame, columns=columns, show="headings", height=10)
        self.cart_tree.heading("Name", text="Name")
        self.cart_tree.heading("Qty", text="Qty")
        self.cart_tree.heading("Total", text="Total")
        self.cart_tree.column("Name", width=200)
        self.cart_tree.column("Qty", width=50, anchor=tk.CENTER)
        self.cart_tree.column("Total", width=100, anchor=tk.E)
        self.cart_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        cart_scroll = ttk.Scrollbar(cart_frame, orient="vertical", command=self.cart_tree.yview)
        self.cart_tree.configure(yscrollcommand=cart_scroll.set)
        cart_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.cart_tree.bind("<Double-1>", self.edit_cart_quantity)
        self.cart_tree.bind("<<TreeviewSelect>>", self.on_cart_select)
        self.cart_tree.bind("<Up>", lambda e: self._nav_cart(-1))
        self.cart_tree.bind("<Down>", lambda e: self._nav_cart(1))

        # Right Panel: Action Area
        self.current_selection_label = tk.Label(right_panel, text="No item selected", bg="white", font=self.font_bold)
        self.current_selection_label.pack(pady=10, padx=10, fill=tk.X)

        # Quantity Controls
        qty_frame = tk.Frame(right_panel, bg="white")
        qty_frame.pack(pady=10, padx=10)

        self.btn_minus = tk.Button(qty_frame, text="-", command=self.decrease_quantity, bg="#e74c3c", fg="white", font=("Arial", 12, "bold"), width=5, pady=5)
        self.btn_minus.pack(side=tk.LEFT, padx=2)

        self.cart_qty_entry = tk.Entry(qty_frame, font=self.font_code, justify='center', width=10)
        self.cart_qty_entry.pack(side=tk.LEFT, padx=2)

        self.btn_plus = tk.Button(qty_frame, text="+", command=self.increase_quantity, bg="#27ae60", fg="white", font=("Arial", 12, "bold"), width=5, pady=5)
        self.btn_plus.pack(side=tk.LEFT, padx=2)

        self.btn_edit_qty = tk.Button(right_panel, text="EDIT QUANTITY", command=self.edit_cart_quantity, bg="#f39c12", fg="white", font=("Arial", 12, "bold"), pady=5)
        self.btn_edit_qty.pack(fill=tk.X, padx=10, pady=5)

        # Cart Total
        self.cart_total_var = tk.StringVar(value="Total: 0 VNĐ")
        tk.Label(right_panel, textvariable=self.cart_total_var, font=self.font_header, bg="white", fg="#27ae60").pack(pady=10, padx=10)

        # Checkout Button
        self.btn_checkout = tk.Button(right_panel, text="CHECKOUT", command=self.checkout, bg="#27ae60", fg="white", font=self.font_header, pady=10)
        self.btn_checkout.pack(fill=tk.X, padx=10, pady=20)

        # Status
        self.sale_status = tk.Label(right_panel, text="", bg="white", font=self.font_bold)
        self.sale_status.pack(fill=tk.X, padx=10, pady=5)

    def add_to_cart(self):
        code = self.code_entry.get()
        if not code:
            messagebox.showwarning("Warning", "Please scan or enter a code")
            return

        item = self.inventory.get_item(code)
        if not item:
            messagebox.showerror("Error", "Item not found")
            return

        try:
            qty = int(self.sell_qty_entry.get())
            if qty <= 0:
                messagebox.showerror("Error", "Quantity must be positive")
                return

            # Check stock against current cart + new qty
            already_in_cart = sum(c['qty'] for c in self.cart if c['code'] == code)
            if item[2] < already_in_cart + qty:
                messagebox.showerror("Error", f"Insufficient stock.\nAvailable: {item[2]}\nIn cart: {already_in_cart}")
                return

            # Check if already in cart to merge
            found = False
            for c in self.cart:
                if c['code'] == code:
                    c['qty'] += qty
                    c['total'] = c['qty'] * c['price']
                    found = True
                    break

            if not found:
                self.cart.append({
                    'code': code,
                    'name': item[1],
                    'qty': qty,
                    'price': item[4],
                    'total': qty * item[4]
                })

            self.update_cart_display()
            self.sale_status.config(text=f"Added {qty}x {item[1]} to cart", fg="blue")
            self.log_activity(f"Cart: Added {qty}x {item[1]}")

            # Select the added item in the cart to allow immediate quantity adjustments
            for child in self.cart_tree.get_children():
                if self.cart_tree.item(child)['values'][0] == item[1]:
                    self.cart_tree.selection_set(child)
                    break

            # Reset for next scan
            self.last_detected_code = ""
            self.sell_qty_entry.delete(0, tk.END)
            self.sell_qty_entry.insert(0, "1")

        except ValueError:
            messagebox.showerror("Error", "Please enter a valid quantity")

    def update_cart_display(self):
        for i in self.cart_tree.get_children():
            self.cart_tree.delete(i)
        
        total_value = 0
        for item in self.cart:
            self.cart_tree.insert("", tk.END, values=(item['name'], item['qty'], f"{item['total']:,.0f}"))
            total_value += item['total']
        
        self.cart_total_var.set(f"Total: {total_value:,.0f} VNĐ")

    def remove_from_cart(self):
        selected = self.cart_tree.selection()
        if not selected:
            return

        idx = self.cart_tree.index(selected[0])
        item = self.cart[idx]
        if item['qty'] > 1:
            item['qty'] -= 1
            item['total'] = item['qty'] * item['price']
            self.log_activity(f"Cart: Decreased {item['name']} qty to {item['qty']}")
        else:
            removed_item = self.cart.pop(idx)
            self.log_activity(f"Cart: Removed {removed_item['name']}")
        self.update_cart_display()

    def checkout(self):
        if not self.cart:
            messagebox.showwarning("Warning", "Cart is empty")
            return

        total_items = sum(c['qty'] for c in self.cart)
        total_val = sum(c['total'] for c in self.cart)

        if not messagebox.askyesno("Confirm Checkout", f"Process sale for {total_items} items?\nTotal: {total_val:,.0f} VNĐ"):
            return

        items_to_sell = [(c['code'], c['qty']) for c in self.cart]
        success, result = self.inventory.sell_batch(items_to_sell)

        if success:
            order_id = result

            # Play cash register sound
            try:
                sound_path = os.path.join('assets', 'cash_register.wav')
                if os.path.exists(sound_path):
                    winsound.PlaySound(sound_path, winsound.SND_FILENAME)
                else:
                    print(f"Cash register sound file not found at {sound_path}")
            except Exception as e:
                print(f"Failed to play sound: {e}")

            # No popup, just log the success
            print(f"Checkout Success: Order ID {order_id}, Sold {total_items} items")
            self.log_activity(f"Checkout: {total_items} items, {total_val:,.0f} VNĐ (Order: {order_id})")

            if messagebox.askyesno("Print Receipt", "Would you like to print the receipt for this order?"):
                self.print_receipt(order_id)

            self.cart = []
            self.update_cart_display()
            self.update_dashboard()
            self.clear_fields()
        else:
            error_msg = "\n".join(result)
            messagebox.showerror("Error", f"Failed to process sale:\n{error_msg}")

    def increase_quantity(self):
        selected = self.cart_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select an item in the cart first")
            return
        idx = self.cart_tree.index(selected[0])
        item = self.cart[idx]
        code = item['code']
        inventory_item = self.inventory.get_item(code)
        if not inventory_item:
            messagebox.showerror("Error", "Item not found in inventory")
            return
        max_qty = inventory_item[2]  # stock
        already_in_cart = sum(c['qty'] for c in self.cart if c['code'] == code)
        if already_in_cart >= max_qty:
            messagebox.showerror("Error", f"Cannot increase quantity. Maximum stock reached ({max_qty})")
            return
        item['qty'] += 1
        item['total'] = item['qty'] * item['price']
        self.update_cart_display()
        # Reselect the item after update
        if idx < len(self.cart):
            self.cart_tree.selection_set(self.cart_tree.get_children()[idx])
        self.log_activity(f"Cart: Increased {item['name']} qty to {item['qty']}")

    def decrease_quantity(self):
        selected = self.cart_tree.selection()
        if not selected:
            messagebox.showwarning("Warning", "Please select an item in the cart first")
            return
        idx = self.cart_tree.index(selected[0])
        item = self.cart[idx]
        if item['qty'] > 1:
            item['qty'] -= 1
            item['total'] = item['qty'] * item['price']
            self.update_cart_display()
            # Reselect the item after update
            if idx < len(self.cart):
                self.cart_tree.selection_set(self.cart_tree.get_children()[idx])
            self.log_activity(f"Cart: Decreased {item['name']} qty to {item['qty']}")
        else:
            removed_item = self.cart.pop(idx)
            self.update_cart_display()
            self.log_activity(f"Cart: Removed {removed_item['name']}")

    def edit_cart_quantity(self, event=None):
        selected = self.cart_tree.selection()
        if not selected:
            return
        idx = self.cart_tree.index(selected[0])
        item = self.cart[idx]
        code = item['code']
        current_qty = item['qty']
        inventory_item = self.inventory.get_item(code)
        if not inventory_item:
            messagebox.showerror("Error", "Item not found in inventory")
            return
        max_qty = inventory_item[2]  # stock
        new_qty = simpledialog.askinteger("Edit Quantity", f"Enter new quantity for {item['name']} (max {max_qty}):", initialvalue=current_qty, minvalue=0, maxvalue=max_qty)
        if new_qty is None:  # cancelled
            return
        if new_qty == 0:
            self.cart.pop(idx)
        else:
            item['qty'] = new_qty
            item['total'] = new_qty * item['price']
        self.update_cart_display()
        self.log_activity(f"Cart: Edited {item['name']} qty to {new_qty}")

    def on_cart_select(self, event):
        selected = self.cart_tree.selection()
        if selected:
            idx = self.cart_tree.index(selected[0])
            item = self.cart[idx]
            self.current_selection_label.config(text=f"Selected: {item['name']}")
            self.cart_qty_entry.delete(0, tk.END)
            self.cart_qty_entry.insert(0, str(item['qty']))
        else:
            self.current_selection_label.config(text="No item selected")
            self.cart_qty_entry.delete(0, tk.END)

    def _nav_cart(self, delta):
        selected = self.cart_tree.selection()
        idx = 0
        if selected:
            idx = self.cart_tree.index(selected[0]) + delta
        else:
            idx = 0 if delta > 0 else len(self.cart) - 1
        if 0 <= idx < len(self.cart):
            self.cart_tree.selection_set(self.cart_tree.get_children()[idx])

    def clear_fields(self):
        self.last_detected_code = ""
        self.code_entry.delete(0, tk.END)
        if self.role == 'admin' and hasattr(self, 'entries'):
            for e in self.entries.values():
                try:
                    e.delete(0, tk.END)
                except:
                    pass
            if hasattr(self, 'no_exp_var'):
                self.no_exp_var.set(True)
                self.toggle_exp_entry()
        self.status_label.config(text="Ready to Scan", fg="#2c3e50")
        if hasattr(self, 'sale_status'):
            self.sale_status.config(text="")
        if hasattr(self, 'sale_name_var'):
            self.sale_name_var.set("Scan an item...")
            self.sale_price_var.set("Price: -")
            self.sale_stock_var.set("Stock: -")
        if hasattr(self, 'sale_search_var'):
            self.sale_search_var.set("")
        self.log_activity("Fields cleared")

    def toggle_mode(self):
        self.mode = "QR" if self.mode == "Barcode" else "Barcode"
        self.mode_btn.config(text=f"Mode: {self.mode}")

    def update_video_feed(self):
        frame = self.camera.capture_frame()
        if frame is not None:
            # 1. Process Frame for display
            # We call this first to get the drawn boxes and status string
            processed_frame, status = self.readers[self.mode].detect_and_draw(frame, self.inventory, self.mode)

            # 2. Extract data using the unified (data, bbox) contract
            try:
                data, _ = self.readers[self.mode].detect_and_decode(frame)
            except Exception:
                data = None

            if data:
                # Play beep on detection
                try:
                    winsound.Beep(1000, 150)
                except:
                    pass
                self.on_code_detected(data)
            else:
                # No valid code this frame: show scanning status
                self.status_label.config(text=status, fg="#2c3e50")

            # 3. Update Canvas
            img = Image.fromarray(cv2.cvtColor(processed_frame, cv2.COLOR_BGR2RGB))
            
            # Dynamic resizing: use label size, fallback to 640x480 if not rendered
            vw = self.video_label.winfo_width()
            vh = self.video_label.winfo_height()
            
            # Subtract border/padding if necessary
            if vw > 100:
                vw -= 10
                vh -= 10
            else:
                vw, vh = 640, 480

            imgtk = ImageTk.PhotoImage(image=img.resize((vw, vh)))
            self.video_label.imgtk = imgtk
            self.video_label.configure(image=imgtk)

        # Loop the feed
        self.after_id = self.root.after(15, self.update_video_feed)

    def on_code_detected(self, code):
        current_time = time.time()
        if current_time - self.last_scan_time < 1.0:  # 1 second cooldown to prevent multiple scans
            return
        if code == self.last_detected_code:
            return
        self.last_detected_code = code
        self.last_scan_time = current_time



        self.code_entry.delete(0, tk.END)
        self.code_entry.insert(0, code)

        item = self.inventory.get_item(code)
        if item:
            self.status_label.config(text=f"Match: {item[1]}", fg="green")
            # Auto-fill manage fields
            if self.current_mode == 'manage' and self.role == 'admin' and hasattr(self, 'entries'):
                fields = ["Name", "Stock", "Cost (VNĐ)", "Price (VNĐ)"]
                for i, f in enumerate(fields):
                    self.entries[f].delete(0, tk.END)
                    self.entries[f].insert(0, str(item[i + 1]))

                # Fill new fields
                self.category_entry.delete(0, tk.END)
                self.category_entry.insert(0, str(item[7]))
                self.unit_entry.delete(0, tk.END)
                self.unit_entry.insert(0, str(item[8]))
                self.low_stock_entry.delete(0, tk.END)
                self.low_stock_entry.insert(0, str(item[9]))

                # Set dates if available
                try:
                    self.mfg_entry.set_date(datetime.strptime(item[5], '%Y-%m-%d'))
                    if item[6]:  # expiration_date
                        self.exp_entry.set_date(datetime.strptime(item[6], '%Y-%m-%d'))
                        self.no_exp_var.set(False)
                    else:
                        self.no_exp_var.set(True)
                except:
                    pass
                self.toggle_exp_entry()

            # Update Sales vars
            if self.current_mode == 'sales' and hasattr(self, 'sale_name_var'):
                self.sale_name_var.set(item[1])
                self.sale_price_var.set(f"Price: {item[4]:,.0f} VNĐ")
                self.sale_stock_var.set(f"Stock: {item[2]}")
                self.sell_qty_entry.focus_set()
            self.log_activity(f"Scanned: {item[1]} ({code})")

            # Auto-add to cart if in Sales mode
            if self.current_mode == 'sales':
                if code == self.last_scanned_code:
                    # Duplicate scan prevention: ignore consecutive scans of the same item
                    pass
                else:
                    self.last_scanned_code = code
                    self.sell_qty_entry.delete(0, tk.END)
                    self.sell_qty_entry.insert(0, "1")
                    self.add_to_cart()
        else:
            self.status_label.config(text="Unknown", fg="orange")

            if self.current_mode == 'manage' and self.role == 'admin' and hasattr(self, 'entries'):
                # Clear management fields for new item entry
                for e in self.entries.values():
                    e.delete(0, tk.END)

                # Reset dates to today
                self.mfg_entry.set_date(datetime.now())
                self.no_exp_var.set(True)
                self.toggle_exp_entry()

            # Update Sales vars
            if self.current_mode == 'sales' and hasattr(self, 'sale_name_var'):
                self.sale_name_var.set("Unknown")
                self.sale_price_var.set("Price: -")
                self.sale_stock_var.set("Stock: -")
            self.log_activity(f"Unknown code detected: {code}")

    def _bind_shortcuts(self):
        self.root.bind('<F1>', lambda e: self.toggle_mode())
        self.root.bind('<Control-s>', self._ctrl_s_save)

    def _ctrl_s_save(self, event):
        if self.notebook.select() == str(self.tab_add) and self.role == 'admin':
            self.save_item()

    def save_item(self):
        code = self.code_entry.get()
        if not code:
            messagebox.showwarning("Warning", "Please scan or enter a code")
            return

        try:
            name = self.entries["Name"].get()
            amount = int(self.entries["Stock"].get())
            cost = float(self.entries["Cost (VNĐ)"].get())
            price = float(self.entries["Price (VNĐ)"].get())
            if price <= cost:
                messagebox.showerror("Error", "Price must be strictly higher than cost")
                return
            category = self.category_entry.get() or 'General'
            unit = self.unit_entry.get() or 'pcs'
            low_stock_threshold = int(self.low_stock_entry.get() or 5)
            mfg = self.mfg_entry.get_date().strftime('%Y-%m-%d')
            if self.no_exp_var.get():
                exp = None
            else:
                exp = self.exp_entry.get_date().strftime('%Y-%m-%d')

            if code in self.inventory.items:
                # Update existing item
                self.inventory.update_item(code, name, amount, cost, price, mfg, exp, category, unit, low_stock_threshold)
                messagebox.showinfo("Success", f"Item '{name}' updated successfully!")
                try:
                    winsound.Beep(800, 200)
                except:
                    pass
                self.log_activity(f"Updated: {name} ({code})")
            else:
                # Add new item
                self.inventory.add_item(code, name, amount, cost, price, mfg, exp, category, unit, low_stock_threshold)
                messagebox.showinfo("Success", f"Item '{name}' saved successfully!")
                try:
                    winsound.Beep(800, 200)
                except:
                    pass
                self.log_activity(f"Saved: {name} ({code})")

            self.last_detected_code = "" # Reset to allow re-scan detection if needed
            self.on_code_detected(code) # Refresh UI
            self.update_dashboard()  # Update dashboard for low stock, expiring items, etc.
        except ValueError as e:
            messagebox.showerror("Error", str(e))

    def adjust_stock(self, delta):
        code = self.code_entry.get()
        if not code:
            messagebox.showwarning("Warning", "Please scan or enter a code")
            return

        item = self.inventory.get_item(code)
        if not item:
            messagebox.showerror("Error", "Item not found")
            return

        if self.role != 'admin':
            messagebox.showerror("Access Denied", "Only admins can alter stock levels")
            return

        new_stock = max(0, item[2] + delta)
        # Update
        self.inventory.update_item(code, item[1], new_stock, item[3], item[4], item[5], item[6], item[7], item[8], item[9])
        self.log_activity(f"Stock adjusted: {item[1]} ({code}) by {delta}")
        self.on_code_detected(code)  # Refresh fields
        self.update_dashboard()

    def open_analytics(self):
        AnalyticsWindow(self.root, self.analytics)

    def open_orders(self):
        OrdersWindow(self.root, self.inventory, main_gui=self)

    def open_logs(self):
        LogsWindow(self.root, self.logger)

    def open_users(self):
        UsersWindow(self.root, self.auth)

    def open_dashboard(self):
        DashboardWindow(self.root, self.inventory, self.analytics)

    def logout(self):
        if messagebox.askyesno("Logout", "Are you sure you want to logout?"):
            self.log_activity("User logged out")
            # Destroy all GUI widgets on root
            for widget in self.root.winfo_children():
                widget.destroy()
            # Withdraw root to hide
            self.root.withdraw()
            # Reinitialize login screen
            LoginWindow(self.root)

    def print_receipt(self, order_id):
        order = self.inventory.get_order(order_id)
        if not order:
            messagebox.showerror("Error", "Order not found")
            return
        
        receipt_text = "-------------------------------------------\n"
        receipt_text += "            INVENTORY SYSTEM\n"
        receipt_text += "               RECEIPT\n"
        receipt_text += "-------------------------------------------\n"
        receipt_text += f"Order ID: {order['order_id']}\n"
        receipt_text += f"Date:     {order['date']}\n"
        receipt_text += "-------------------------------------------\n"
        receipt_text += f"{'Item':<25} {'Qty':<5} {'Total':>10}\n"
        receipt_text += "-------------------------------------------\n"
        
        for item in order['items']:
            name = item['name'][:24] # Truncate if too long
            receipt_text += f"{name:<25} {item['amount']:<5} {item['total']:>10,.0f}\n"
            
        receipt_text += "-------------------------------------------\n"
        receipt_text += f"{'TOTAL:':<30} {order['total']:>10,.0f} VNĐ\n"
        receipt_text += "-------------------------------------------\n"
        receipt_text += "            THANK YOU!\n"
        receipt_text += "-------------------------------------------\n"

        # Open Preview Window
        ReceiptPreviewWindow(self.root, receipt_text, order_id)

    def print_refund_receipt(self, refund_id):
        refund = next((r for r in self.inventory.refunds if r['refund_id'] == refund_id), None)
        if not refund:
            messagebox.showerror("Error", "Refund not found")
            return

        receipt_text = "-------------------------------------------\n"
        receipt_text += "            INVENTORY SYSTEM\n"
        receipt_text += "           REFUND RECEIPT\n"
        receipt_text += "-------------------------------------------\n"
        receipt_text += f"Refund ID: {refund['refund_id']}\n"
        receipt_text += f"Order ID:  {refund['order_id']}\n"
        receipt_text += f"Date:      {refund['date']}\n"
        receipt_text += "-------------------------------------------\n"
        receipt_text += f"{'Item':<25} {'Qty':<5} {'Total':>10}\n"
        receipt_text += "-------------------------------------------\n"

        for item in refund['items']:
            name = self.inventory.get_item(item['code'])
            name = name[1] if name else item['code']  # Get name from inventory
            name = name[:24]
            receipt_text += f"{name:<25} {item['amount']:<5} {item['total']:>10,.0f}\n"

        receipt_text += "-------------------------------------------\n"
        receipt_text += f"{'REFUND TOTAL:':<30} {refund['total']:>10,.0f} VNĐ\n"
        receipt_text += "-------------------------------------------\n"
        receipt_text += "         REFUND PROCESSED\n"
        receipt_text += "-------------------------------------------\n"

        # Open Preview Window
        ReceiptPreviewWindow(self.root, receipt_text, refund_id)

    def open_inventory(self):
        ItemsWindow(self.root, self.inventory, main_gui=self)

    def log_activity(self, message):
        time_str = datetime.now().strftime("%H:%M:%S")
        self.activity_list.insert(0, f"[{time_str}] {message}")
        if self.activity_list.size() > 50:
            self.activity_list.delete(tk.END)
        # Log to persistent logger
        self.logger.log("activity", message, user=self.username)

    def _update_sale_search(self, *args):
        query = self.sale_search_var.get().lower()
        self.sale_search_listbox.delete(0, tk.END)
        if not query:
            return
        
        matches = []
        for item in self.inventory.get_all_items():
            # item: (code, name, stock, cost, price, mfg, exp)
            if query in item[0].lower() or query in item[1].lower():
                matches.append(f"{item[1]} ({item[0]})")
        
        for m in matches[:10]: # Limit to 10 results for performance/UI
            self.sale_search_listbox.insert(tk.END, m)

    def _on_sale_search_select(self, event):
        selection = self.sale_search_listbox.curselection()
        if not selection:
            return

        text = self.sale_search_listbox.get(selection[0])
        # Extract barcode from "Name (Barcode)" format
        barcode = text.split(" (")[-1].rstrip(")")

        # Reset last detected to allow refreshing same item if it was just cleared
        self.last_detected_code = ""
        self.on_code_detected(barcode)
        self.sale_search_var.set("")

    def _update_manage_search(self, *args):
        query = self.manage_search_var.get().lower()
        self.manage_search_listbox.delete(0, tk.END)
        if not query:
            return

        matches = []
        for item in self.inventory.get_all_items():
            # item: (code, name, stock, cost, price, mfg, exp)
            if query in item[0].lower() or query in item[1].lower():
                matches.append(f"{item[1]} ({item[0]})")

        for m in matches[:10]: # Limit to 10 results
            self.manage_search_listbox.insert(tk.END, m)

    def _on_manage_search_select(self, event):
        selection = self.manage_search_listbox.curselection()
        if not selection:
            return

        text = self.manage_search_listbox.get(selection[0])
        barcode = text.split(" (")[-1].rstrip(")")

        self.last_detected_code = ""
        self.on_code_detected(barcode)
        self.manage_search_var.set("")
        
    def update_dashboard(self):
        rev, sold = self.inventory.get_today_summary()
        self.rev_label.config(text=f"Today's Revenue: {rev:,.0f} VNĐ")
        self.sold_label.config(text=f"Items Sold: {sold}")

        # Update alerts
        low_stock = self.analytics.get_low_stock_items()
        expiring = self.analytics.get_expiring_soon_items(days=7)
        expired = self.analytics.get_expired_items()
        alerts = []
        if low_stock:
            low_stock_text = ', '.join([f"{i['name']} ({i['stock']})" for i in low_stock[:3]])
            alerts.append(f"Low Stock: {low_stock_text}")
        if expiring:
            expiring_text = ', '.join([f"{i['name']} ({i['days_left']})d" for i in expiring[:3]])
            alerts.append(f"Expiring Soon: {expiring_text}")
        if expired:
            expired_text = ', '.join([i['name'] for i in expired[:3]])
            alerts.append(f"Expired: {expired_text}")
        if hasattr(self, 'alert_label'):
            self.alert_label.config(text=" | ".join(alerts) if alerts else "All good!")

    def switch_to_sales(self):
        if self.current_mode == 'sales':
            return
        self.current_mode = 'sales'
        self._clear_right()
        self._fill_right_sales()

    def switch_to_manage(self):
        if self.role != 'admin':
            messagebox.showerror("Access Denied", "Only admins can access the Manage tab")
            return
        if self.current_mode == 'manage':
            return
        self.current_mode = 'manage'
        self._clear_right()
        self._fill_right_manage()

    def _clear_right(self):
        for w in self.right_panel.scrollable_frame.winfo_children():
            w.destroy()

    def _fill_right_sales(self):
        f = self.right_panel.scrollable_frame
        # Title
        tk.Label(f, text="SALES & CART", font=self.font_header, bg="white", fg="#2980b9").pack(pady=10, fill=tk.X, anchor='center')
        # Manual Search
        search_frame = tk.LabelFrame(f, text="Manual Search (Name or Code)", bg="white", font=self.font_bold, padx=10, pady=5)
        search_frame.pack(fill=tk.X, padx=15, pady=5)
        self.sale_search_var = tk.StringVar()
        self.sale_search_var.trace_add("write", self._update_sale_search)
        self.sale_search_entry = tk.Entry(search_frame, textvariable=self.sale_search_var, font=self.font_main)
        self.sale_search_entry.pack(fill=tk.X, pady=2)
        self.sale_search_listbox = tk.Listbox(search_frame, height=3, font=self.font_small)
        self.sale_search_listbox.pack(fill=tk.X, pady=2)
        self.sale_search_listbox.bind("<<ListboxSelect>>", self._on_sale_search_select)
        # Product Info Display
        self.sale_info_frame = tk.LabelFrame(f, text="Scanned Item Info", bg="white", padx=10, pady=10, font=self.font_bold)
        self.sale_info_frame.pack(fill=tk.X, padx=15, pady=5)
        self.sale_name_var = tk.StringVar(value="Scan an item...")
        tk.Label(self.sale_info_frame, textvariable=self.sale_name_var, font=self.font_header, bg="white", fg="#2980b9").pack(anchor=tk.W)
        self.sale_price_var = tk.StringVar(value="Price: -")
        tk.Label(self.sale_info_frame, textvariable=self.sale_price_var, bg="white", font=self.font_main).pack(anchor=tk.W)
        self.sale_stock_var = tk.StringVar(value="Stock: -")
        tk.Label(self.sale_info_frame, textvariable=self.sale_stock_var, bg="white", font=self.font_main).pack(anchor=tk.W)
        tk.Label(f, text="Quantity to Add", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(5, 2))
        self.sell_qty_entry = tk.Entry(f, font=self.font_code, justify='center')
        self.sell_qty_entry.insert(0, "1")
        self.sell_qty_entry.pack(fill=tk.X, padx=15, pady=2)
        self.sell_qty_entry.bind('<Return>', lambda e: self.add_to_cart())
        tk.Button(f, text="ADD TO CART", command=self.add_to_cart, bg="#3498db", fg="white", font=self.font_header, pady=12).pack(pady=5, fill=tk.X, padx=15)
        # Split into left and right panels
        left_panel = tk.Frame(f, bg="white")
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right_panel = tk.Frame(f, bg="white", width=350, relief=tk.RIDGE, bd=1)
        right_panel.pack(side=tk.RIGHT, fill=tk.Y, padx=10, pady=10)
        right_panel.pack_propagate(False)
        # Left Panel: Current Cart
        tk.Label(left_panel, text="Current Cart", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(5, 2))
        cart_frame = tk.Frame(left_panel, bg="white")
        cart_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=5)
        columns = ("Name", "Qty", "Total")
        self.cart_tree = ttk.Treeview(cart_frame, columns=columns, show="headings", height=15)
        self.cart_tree.heading("Name", text="Name")
        self.cart_tree.heading("Qty", text="Qty")
        self.cart_tree.heading("Total", text="Total")
        self.cart_tree.column("Name", width=200)
        self.cart_tree.column("Qty", width=50, anchor=tk.CENTER)
        self.cart_tree.column("Total", width=100, anchor=tk.E)
        self.cart_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        cart_scroll = ttk.Scrollbar(cart_frame, orient="vertical", command=self.cart_tree.yview)
        self.cart_tree.configure(yscrollcommand=cart_scroll.set)
        cart_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.cart_tree.bind("<Double-1>", self.edit_cart_quantity)
        self.cart_tree.bind("<<TreeviewSelect>>", self.on_cart_select)
        self.cart_tree.bind("<Up>", lambda e: self._nav_cart(-1))
        self.cart_tree.bind("<Down>", lambda e: self._nav_cart(1))
        # Right Panel: Action Area
        self.current_selection_label = tk.Label(right_panel, text="No item selected", bg="white", font=self.font_bold)
        self.current_selection_label.pack(pady=10, padx=10, fill=tk.X)
        # Quantity Controls
        qty_frame = tk.Frame(right_panel, bg="white")
        qty_frame.pack(pady=10, padx=10)
        self.btn_minus = tk.Button(qty_frame, text="-", command=self.decrease_quantity, bg="#e74c3c", fg="white", font=("Arial", 14, "bold"), width=5, pady=5)
        self.btn_minus.pack(side=tk.LEFT, padx=2)
        self.cart_qty_entry = tk.Entry(qty_frame, font=self.font_code, justify='center', width=10)
        self.cart_qty_entry.pack(side=tk.LEFT, padx=2)
        self.btn_plus = tk.Button(qty_frame, text="+", command=self.increase_quantity, bg="#27ae60", fg="white", font=("Arial", 14, "bold"), width=5, pady=5)
        self.btn_plus.pack(side=tk.LEFT, padx=2)
        self.btn_edit_qty = tk.Button(right_panel, text="EDIT QUANTITY", command=self.edit_cart_quantity, bg="#f39c12", fg="white", font=("Arial", 14, "bold"), pady=5)
        self.btn_edit_qty.pack(fill=tk.X, padx=10, pady=5)
        # Cart Total
        self.cart_total_var = tk.StringVar(value="Total: 0 VNĐ")
        tk.Label(right_panel, textvariable=self.cart_total_var, font=self.font_header, bg="white", fg="#27ae60").pack(pady=10, padx=10)
        # Checkout Button
        self.btn_checkout = tk.Button(right_panel, text="CHECKOUT", command=self.checkout, bg="#27ae60", fg="white", font=self.font_header, pady=15)
        self.btn_checkout.pack(fill=tk.X, padx=10, pady=20)
        # Status
        self.sale_status = tk.Label(right_panel, text="", bg="white", font=self.font_bold)
        self.sale_status.pack(fill=tk.X, padx=10, pady=5)

    def _fill_right_manage(self):
        f = self.right_panel.scrollable_frame
        tk.Label(f, text="MANAGE INVENTORY", font=self.font_header, bg="white", fg="#2980b9").pack(pady=5, fill=tk.X, anchor='center')
        # Search for item
        search_frame = tk.LabelFrame(f, text="Search Item (by Code or Name)", bg="white", font=self.font_bold, padx=10, pady=5)
        search_frame.pack(fill=tk.X, padx=15, pady=2)
        self.manage_search_var = tk.StringVar()
        self.manage_search_var.trace_add("write", self._update_manage_search)
        self.manage_search_entry = tk.Entry(search_frame, textvariable=self.manage_search_var, font=self.font_main)
        self.manage_search_entry.pack(fill=tk.X, pady=2)
        self.manage_search_listbox = tk.Listbox(search_frame, height=3, font=self.font_small)
        self.manage_search_listbox.pack(fill=tk.X, pady=2)
        self.manage_search_listbox.bind("<<ListboxSelect>>", self._on_manage_search_select)
        labels = ["Name", "Stock", "Cost (VNĐ)", "Price (VNĐ)"]
        self.entries = {}
        for lab in labels:
            tk.Label(f, text=lab, bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(2, 0))
            e = tk.Entry(f, font=self.font_main)
            e.pack(fill=tk.X, padx=15, pady=1)
            self.entries[lab] = e
        tk.Label(f, text="Category", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(5, 0))
        self.category_entry = tk.Entry(f, font=self.font_main)
        self.category_entry.pack(fill=tk.X, padx=15, pady=2)
        tk.Label(f, text="Unit", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(5, 0))
        self.unit_entry = tk.Entry(f, font=self.font_main)
        self.unit_entry.pack(fill=tk.X, padx=15, pady=2)
        tk.Label(f, text="Low Stock Threshold", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(5, 0))
        self.low_stock_entry = tk.Entry(f, font=self.font_main)
        self.low_stock_entry.pack(fill=tk.X, padx=15, pady=2)
        tk.Label(f, text="Expiration Options", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(10, 0))
        self.no_exp_var = tk.BooleanVar(value=True)
        self.no_exp_check = tk.Checkbutton(f, text="No Expiration Date", variable=self.no_exp_var, command=self.toggle_exp_entry, bg="white")
        self.no_exp_check.pack(anchor=tk.W, padx=15, pady=2)
        tk.Label(f, text="Mfg Date", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(5, 0))
        self.mfg_entry = DateEntry(f, width=12, background='darkblue', foreground='white', borderwidth=2, font=self.font_main)
        self.mfg_entry.pack(fill=tk.X, padx=15, pady=2)
        tk.Label(f, text="Exp Date", bg="white", font=self.font_bold).pack(anchor=tk.W, padx=15, pady=(5, 0))
        self.exp_entry = DateEntry(f, width=12, background='darkblue', foreground='white', borderwidth=2, font=self.font_main)
        self.exp_entry.pack(fill=tk.X, padx=15, pady=2)
        self.toggle_exp_entry()  # Initialize state
        # Quick stock adjustment buttons
        stock_adj_frame = tk.Frame(f, bg="white")
        stock_adj_frame.pack(fill=tk.X, padx=15, pady=5)
        tk.Button(stock_adj_frame, text="+1 Stock", command=lambda: self.adjust_stock(1), bg="#27ae60", fg="white", font=self.font_bold, width=12, pady=8).pack(side=tk.LEFT, padx=5)
        tk.Button(stock_adj_frame, text="-1 Stock", command=lambda: self.adjust_stock(-1), bg="#e74c3c", fg="white", font=self.font_bold, width=12, pady=8).pack(side=tk.LEFT, padx=5)
        tk.Button(f, text="SAVE CHANGES", command=self.save_item, bg="#2980b9", fg="white", font=self.font_header, pady=12).pack(pady=15, fill=tk.X, padx=15)

    def switch_to_dashboard(self):
        if self.current_mode == 'dashboard':
            return
        self.current_mode = 'dashboard'
        self._clear_right()
        self._fill_right_dashboard()

    def _fill_right_dashboard(self):
        f = self.right_panel.scrollable_frame
        tk.Label(f, text="DASHBOARD", font=self.font_header, bg="white", fg="#2980b9").pack(pady=10, fill=tk.X, anchor='center')
        # Today's Summary
        summary_frame = tk.LabelFrame(f, text="Today's Summary", bg="white", padx=10, pady=10, font=self.font_bold)
        summary_frame.pack(fill=tk.X, padx=15, pady=5)
        rev, sold = self.inventory.get_today_summary()
        tk.Label(summary_frame, text=f"Revenue: {rev:,.0f} VNĐ", font=("Segoe UI", 16, "bold"), bg="white", fg="#27ae60").pack(anchor=tk.W)
        tk.Label(summary_frame, text=f"Items Sold: {sold}", font=("Segoe UI", 14), bg="white").pack(anchor=tk.W)
        # Quick Actions
        actions_frame = tk.LabelFrame(f, text="Quick Actions", bg="white", padx=10, pady=10, font=self.font_bold)
        actions_frame.pack(fill=tk.X, padx=15, pady=5)
        tk.Button(actions_frame, text="Open Inventory", command=self.open_inventory, bg="#3498db", fg="white", font=self.font_bold, pady=8).pack(fill=tk.X, pady=2)
        tk.Button(actions_frame, text="View Analytics", command=self.open_analytics, bg="#8e44ad", fg="white", font=self.font_bold, pady=8).pack(fill=tk.X, pady=2)
        tk.Button(actions_frame, text="Order History", command=self.open_orders, bg="#34495e", fg="white", font=self.font_bold, pady=8).pack(fill=tk.X, pady=2)
        # Alerts
        low_stock = self.analytics.get_low_stock_items()
        expiring = self.analytics.get_expiring_soon_items(days=7)
        expired = self.analytics.get_expired_items()
        popular = self.analytics.get_popular_items(limit=3)
        alerts = []
        if low_stock:
            low_stock_text = ', '.join([f"{i['name']} ({i['stock']})" for i in low_stock[:5]])
            alerts.append(f"Low Stock: {low_stock_text}")
        if expiring:
            expiring_text = ', '.join([f"{i['name']} ({i['days_left']})d" for i in expiring[:5]])
            alerts.append(f"Expiring Soon: {expiring_text}")
        if expired:
            expired_text = ', '.join([i['name'] for i in expired[:5]])
            alerts.append(f"Expired: {expired_text}")
        if popular:
            popular_text = ', '.join([f"{name} ({count})" for name, count in popular])
            alerts.append(f"Popular: {popular_text}")
        if alerts:
            alert_frame = tk.LabelFrame(f, text="Alerts", bg="white", padx=10, pady=10, font=self.font_bold, fg="#e74c3c")
            alert_frame.pack(fill=tk.X, padx=15, pady=5)
            for alert in alerts:
                tk.Label(alert_frame, text=alert, font=("Segoe UI", 12), bg="white", fg="#e74c3c", wraplength=500, justify=tk.LEFT).pack(anchor=tk.W)
        else:
            tk.Label(f, text="All good!", font=("Segoe UI", 14), bg="white", fg="#27ae60").pack(anchor=tk.W, padx=15, pady=10)
