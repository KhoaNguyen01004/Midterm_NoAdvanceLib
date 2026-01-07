import tkinter as tk
from src.gui.gui import LoginWindow

if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()  # Hide main window initially
    LoginWindow(root)
    root.mainloop()
