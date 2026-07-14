# ui/pages/styles.py

DARK = """
QWidget { background-color: #0f172a; color: #e2e8f0; font-size: 13px; }
QListWidget { background-color: #1e293b; border: none; border-right: 1px solid #334155; font-size: 13px; }
QListWidget::item { padding: 12px 16px; border-radius: 6px; }
QListWidget::item:selected { background-color: #2563eb; color: white; }
QListWidget::item:hover { background-color: #1d4ed8; }
QPushButton { background-color: #2563eb; color: white; padding: 7px 14px; border-radius: 6px; border: none; }
QPushButton:hover { background-color: #1d4ed8; }
QPushButton#stop { background-color: #dc2626; }
QPushButton#stop:hover { background-color: #b91c1c; }
QComboBox { background-color: #1e293b; border: 1px solid #334155; border-radius: 6px; padding: 5px 10px; }
QFrame#card { background-color: #1e293b; border-radius: 10px; border: 1px solid #334155; }
QLabel#title { font-size: 18px; font-weight: bold; color: #60a5fa; }
QLabel#subtitle { color: #94a3b8; font-size: 12px; }
QLabel#band { font-size: 20px; font-weight: bold; color: #34d399; }
QLabel#bandname { font-size: 11px; color: #94a3b8; }
QLineEdit { background-color: #1e293b; border: 1px solid #334155; border-radius: 6px; padding: 6px 10px; }
"""