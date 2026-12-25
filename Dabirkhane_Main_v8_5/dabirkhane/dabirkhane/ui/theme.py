"""ظاهر برنامه (نسخه ۸٫۲ — پالت تخت و مینیمال، بازخورد ۱۷): نوار کناری سرمه‌ای یکدست بدون گرادیان،
دکمه‌های تخت بدون گرادیان، کارت‌های روشن با حاشیه‌ی ملایم و گوشه‌های کوچک.

رنگ‌های پایه: سرمه‌ای #12365e برای نوار کناری و هدر، آبی #2563eb برای انتخاب‌ها،
زمینه‌ی روشن #f4f6f9 و کارت‌های پاستلی ملایم.
"""
PRIMARY = '#2563eb'
PRIMARY_DARK = '#12365e'
PRIMARY_LIGHT = '#2563eb'
ACCENT = '#0d9488'
ACCENT2 = '#7c3aed'
BG = '#f4f6f9'
SURFACE = '#ffffff'
TEXT = '#1c2b3a'
MUTED = '#64748b'
BORDER = '#d7e0ec'
DANGER = '#dc2626'
SUCCESS = '#16a34a'
NAVY = '#12365e'

# رنگ کارت‌های آماری (پس‌زمینه‌ی ملایم پاستلی، رنگ تأکید) — نسخه ۸٫۲: تخت‌تر و کم‌اشباع‌تر (بازخورد ۱۷)
CARD_COLORS = [('#e9f5ec', '#1a7f42'), ('#e9effa', '#2563eb'), ('#fbeee6', '#c2410c'), ('#f0eafb', '#6d28d9'),
               ('#e4f2ef', '#0f766e'), ('#fbeaea', '#b91c1c'), ('#eef0fa', '#4338ca'), ('#faf5e0', '#a16207'),
               ('#e8f2fb', '#0369a1'), ('#faeaf2', '#be185d'), ('#e6f3ee', '#047857'), ('#f1e9fa', '#7e22ce')]

# رنگ کارت‌های KPI داشبورد به ترتیب: موجودی، درآمد ماه، هزینه ماه، اقدامات روزانه، پروژه‌های فعال، درخواست‌های مردمی
KPI_COLORS = [('#e9f5ec', '#1a7f42'), ('#e9effa', '#2563eb'), ('#fbeee6', '#c2410c'), ('#e4f2ef', '#0f766e'),
              ('#f0eafb', '#6d28d9'), ('#fbeaea', '#b91c1c')]

# پس‌زمینه‌ی نشان‌های وضعیت (مثل «در حال اجرا» سبز، «تکمیل شده» آبی، «متوقف» نارنجی)
BADGE_BG = {'در حال اجرا': '#e3f6e9', 'انجام شد': '#e3f6e9', 'تحویل قطعی': '#e3f6e9', 'برگزار شد': '#e3f6e9',
            'فعال': '#e3f6e9', 'تکمیل شده': '#e3effc', 'تحویل موقت': '#e3effc', 'صادره': '#e3effc',
            'تأیید شده': '#e3effc', 'تمام‌شده': '#e3effc',
            'متوقف': '#fdeee0', 'در انتظار': '#fdeee0', 'جدید': '#fdeee0', 'معوق': '#fdeaea',
            'لغو شده': '#fdeaea', 'فسخ‌شده': '#fdeaea'}

FIELD_H = 20   # حداقل ارتفاع کادرهای ورودی — نسخه ۸٫۵ (بازخورد ۸): حدود ۴۰٪ کوچک‌تر تا فرم‌ها بی‌دلیل بلند نشوند

STYLE = f"""
QWidget {{ color: {TEXT}; font-size: 9pt; }}
QMainWindow, QDialog, QScrollArea, QStackedWidget, #page {{ background: {BG}; }}
QScrollArea {{ border: 0; }}
#header {{ background: {PRIMARY_DARK}; }}
QLabel#headerTitle {{ color: white; font-size: 12.5pt; font-weight: bold; background: transparent; }}
QLabel#headerPage {{ color: #bcd6f5; font-size: 10pt; font-weight: 600; background: transparent; }}
QLabel#headerSub {{ color: #9fc0ea; font-size: 8.5pt; background: transparent; }}
QLabel#headerClock {{ color: white; font-size: 10pt; font-weight: bold; background: transparent; }}
#header QPushButton {{ background: rgba(255,255,255,0.16); color: white; padding: 4px 10px; }}
#header QPushButton:hover {{ background: rgba(255,255,255,0.30); }}
#header QPushButton#dashBtn {{ background: {PRIMARY_LIGHT}; color: white; }}
#header QPushButton#dashBtn:hover {{ background: #3b82f6; }}
QLabel#userChip {{ background: rgba(255,255,255,0.14); color: white; border-radius: 9px; padding: 4px 10px; font-weight: 600; }}
#sidebar {{ background: {PRIMARY_DARK}; }}
QListWidget#nav {{ background: transparent; border: 0; outline: 0; padding: 4px; }}
QListWidget#nav::item {{ color: #d7e6f7; padding: 5px 9px; margin: 1px 3px; border-radius: 6px; font-weight: 600; }}
QListWidget#nav::item:hover {{ background: rgba(255,255,255,0.08); }}
QListWidget#nav::item:selected {{ background: #2563eb; color: white; }}
QListWidget#nav::item:disabled {{ color: #9db8d8; background: transparent; font-size: 8.5pt; font-weight: bold; padding: 6px 9px 2px 9px; }}
QTabWidget::pane {{ border: 0; background: {BG}; }}
QTabBar::tab {{ background: {SURFACE}; color: {MUTED}; padding: 4px 10px; margin: 1px; border-radius: 6px; font-weight: 600; }}
QTabBar::tab:selected {{ background: {PRIMARY}; color: white; }}
QFrame#card, QGroupBox {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 9px; }}
QGroupBox {{ margin-top: 9px; padding: 6px; font-weight: bold; color: {PRIMARY}; }}
QGroupBox::title {{ subcontrol-origin: margin; subcontrol-position: top right; padding: 0 8px; }}
QFrame#section {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 9px; }}
QFrame#section[nested="true"] {{ background: #f7f9fc; border: 1px solid #e2e9f3; }}
QLabel#sectionTitle {{ color: {PRIMARY}; font-weight: bold; font-size: 10.5pt; }}
QToolButton {{ border: 0; padding: 2px; }}
QLabel#hint {{ color: {MUTED}; font-size: 8.5pt; }}
QLabel#title {{ color: {PRIMARY}; font-size: 11.5pt; font-weight: bold; }}
QLabel#cardNum {{ font-size: 15pt; font-weight: bold; background: transparent; }}
QLabel#cardLab {{ font-size: 8.5pt; font-weight: 600; background: transparent; }}
QLabel#kpiNum {{ font-size: 10.5pt; font-weight: bold; background: transparent; }}
QLabel#kpiLab {{ font-size: 8.5pt; font-weight: 700; color: {TEXT}; background: transparent; }}
QLabel#kpiUnit {{ font-size: 8pt; color: {MUTED}; background: transparent; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; padding: 1px 6px; min-height: {FIELD_H}px; }}
QPlainTextEdit, QTextEdit {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; padding: 3px 6px; min-height: {FIELD_H + 4}px; }}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QSpinBox:focus {{ border: 2px solid {PRIMARY_LIGHT}; }}
QLineEdit:read-only {{ background: #eef4fb; color: {MUTED}; }}
QComboBox::drop-down {{ border: 0; width: 20px; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; selection-background-color: {PRIMARY_LIGHT}; selection-color: white; min-height: 18px; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 14px; }}
QPushButton {{ background: {PRIMARY}; color: white; border: 0; border-radius: 6px; padding: 4px 10px; font-weight: 600; min-height: 14px; }}
QPushButton:hover {{ background: #3b76f0; }}
QPushButton:pressed {{ background: #1d4fc4; }}
QPushButton:disabled {{ background: {BORDER}; color: {MUTED}; }}
QPushButton[kind="secondary"] {{ background: #e8eef6; color: {PRIMARY_DARK}; }}
QPushButton[kind="secondary"]:hover {{ background: #dbe6f3; }}
QPushButton[kind="secondary"]:pressed {{ background: #cfdef0; }}
QPushButton[kind="danger"] {{ background: {DANGER}; color: white; }}
QPushButton[kind="danger"]:hover {{ background: #ef4444; }}
QTableWidget, QListWidget {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; alternate-background-color: #f2f7fd; }}
QTableWidget::item:selected, QListWidget::item:selected {{ background: {PRIMARY_LIGHT}; color: white; }}
QHeaderView::section {{ background: #eef2f8; color: {PRIMARY_DARK}; border: 0; border-bottom: 1px solid {BORDER}; padding: 3px; font-weight: bold; }}
QCheckBox {{ spacing: 5px; min-height: 18px; }}
QStatusBar {{ background: {PRIMARY_DARK}; color: #d7e6f7; }}
QStatusBar QLabel {{ color: #d7e6f7; }}
QScrollBar:vertical {{ background: transparent; width: 12px; }}
QScrollBar::handle:vertical {{ background: #b4cdeb; border-radius: 5px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; }}
QScrollBar::handle:horizontal {{ background: #b4cdeb; border-radius: 5px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
"""
