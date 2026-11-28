STYLE = """
* { font-family: 'Segoe UI'; font-size: 14px; color: #202437; }
QMainWindow, QWidget#shell { background: #f6f7fb; }
QWidget#sidebar { background: #ffffff; border-right: 1px solid #e9eaf1; }
QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QLabel { background: transparent; }
QLabel#brand { font-size: 24px; font-weight: 800; letter-spacing: -1px; }
QLabel#eyebrow { font-size: 11px; font-weight: 700; letter-spacing: 2px; color: #8b83b2; }
QLabel#title { font-size: 31px; font-weight: 750; letter-spacing: -1px; }
QLabel#subtitle { font-size: 14px; color: #7b8091; }
QLabel#section { font-size: 20px; font-weight: 700; letter-spacing: -0.4px; }
QLabel#muted { color: #85899b; font-size: 12px; }
QLabel#number { font-size: 30px; font-weight: 750; }
QLabel#cardTitle { font-size: 17px; font-weight: 700; }
QLabel#question { font-size: 27px; font-weight: 650; }
QLabel#heroTitle { font-size: 35px; font-weight: 750; color: white; letter-spacing: -1px; }
QLabel#heroText { font-size: 14px; color: #b8bdd5; }
QFrame#card { background: white; border: 1px solid #e9eaf2; border-radius: 18px; }
QFrame#softCard { background: #efecfc; border: 1px solid #e3def6; border-radius: 18px; }
QPushButton { background: white; border: 1px solid #e3e5ee; border-radius: 10px; padding: 11px 17px; font-weight: 600; }
QPushButton:hover { background: #f0edfc; border-color: #b4a5e4; }
QPushButton:pressed { background: #e5def8; }
QPushButton:disabled { color: #9fa3b2; background: #f1f2f6; border-color: #e8e9ef; }
QPushButton#primary { background: #7560d3; border-color: #7560d3; color: white; }
QPushButton#primary:hover { background: #6550c4; }
QPushButton#primary:disabled { background: #c3b9e4; border-color: #c3b9e4; }
QPushButton#dark { background: #252b40; border-color: #252b40; color: white; }
QPushButton#nav { background: transparent; border: none; text-align: left; padding: 13px 18px; color: #85899b; font-weight: 500; }
QPushButton#nav:checked { background: #efebfc; color: #7460c8; font-weight: 700; }
QPushButton#nav:hover { background: #f6f3fd; color: #7460c8; }
QPushButton#link { background: transparent; border: none; color: #7560d3; padding: 6px; }
QPushButton#answer { text-align: left; padding: 19px 22px; font-size: 16px; font-weight: 500; border: 2px solid #e7e8f1; border-radius: 13px; }
QPushButton#answer:hover { background: #f1edfc; border-color: #aa97df; }
QPushButton#correct { text-align: left; padding: 19px 22px; font-size: 16px; border: 2px solid #69b696; background: #eaf7f0; color: #287552; }
QPushButton#incorrect { text-align: left; padding: 19px 22px; font-size: 16px; border: 2px solid #d9939b; background: #fff0f1; color: #a44853; }
QPushButton#choiceDim { text-align: left; padding: 19px 22px; font-size: 16px; border: 2px solid #edeef4; background: #fafbfc; color: #9c9fae; }
QProgressBar { background: #edeaf5; border: none; border-radius: 4px; height: 7px; max-height: 7px; }
QProgressBar::chunk { background: #8a74db; border-radius: 4px; }
QLineEdit, QComboBox, QSpinBox { background: #fafbfe; padding: 10px; border: 1px solid #e1e3ed; border-radius: 8px; min-height: 20px; }
QComboBox::drop-down { border: none; width: 25px; }
QCheckBox { spacing: 10px; padding: 6px 0; }
QCheckBox::indicator { width: 17px; height: 17px; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 0; }
QScrollBar::handle:vertical { background: #d9d9e7; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QDialog { background: #f7f8fc; }
QToolTip { background: #282d43; color: white; border: none; padding: 8px; }
"""
