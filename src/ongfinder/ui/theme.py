"""Paleta, tipografía y hoja de estilos (QSS) de la interfaz, inspiradas en el panel de Supabase."""
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QPalette

ASSETS = Path(__file__).with_name("assets")

BG = "#171717"
SIDEBAR = "#141414"
SURFACE = "#1c1c1c"
SURFACE_HOVER = "#232323"
INPUT = "#1f1f1f"
BORDER = "#2e2e2e"
BORDER_STRONG = "#3a3a3a"
TEXT = "#ededed"
TEXT_2 = "#a1a1a1"
TEXT_3 = "#707070"
ACCENT = "#3ecf8e"
ACCENT_BG = "#006239"
WARNING = "#f5a524"
DANGER = "#e5484d"

SANS = [".AppleSystemUIFont", "SF Pro Text", "Segoe UI", "Helvetica Neue", "Arial"]
MONO = ["JetBrains Mono", "SF Mono", "Menlo", "Consolas", "DejaVu Sans Mono"]

_PALETA = ["#3ecf8e", "#60a5fa", "#f5a524", "#c084fc", "#f87171", "#2dd4bf", "#f472b6", "#a3e635"]
_ambitos: dict[str, str] = {}
_FORMATOS = {"CSV": "#3ecf8e", "JSON": "#f5a524", "XML": "#60a5fa"}


def register_ambitos(ambitos: list[str]) -> None:
    """Asigna un color distinto a cada ámbito, en el orden en que llegan de la BD."""
    for a in ambitos:
        _ambitos.setdefault(a, _PALETA[len(_ambitos) % len(_PALETA)])


def ambito_color(ambito: str) -> str:
    return _ambitos.get(ambito) or _PALETA[sum(map(ord, ambito or "")) % len(_PALETA)]


def format_color(fmt: str) -> str:
    return _FORMATOS.get(fmt.upper(), TEXT_2)


def font(size: int = 13, weight: QFont.Weight = QFont.Weight.Normal,
         mono: bool = False, spacing: float = 0.0) -> QFont:
    f = QFont()
    f.setFamilies(MONO if mono else SANS)
    f.setPixelSize(size)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return f


def palette() -> QPalette:
    p = QPalette()
    for role, color in ((QPalette.ColorRole.Window, BG), (QPalette.ColorRole.Base, SURFACE),
                        (QPalette.ColorRole.AlternateBase, SURFACE_HOVER),
                        (QPalette.ColorRole.Button, INPUT), (QPalette.ColorRole.Text, TEXT),
                        (QPalette.ColorRole.WindowText, TEXT), (QPalette.ColorRole.ButtonText, TEXT),
                        (QPalette.ColorRole.PlaceholderText, TEXT_3),
                        (QPalette.ColorRole.Highlight, SURFACE_HOVER),
                        (QPalette.ColorRole.HighlightedText, TEXT),
                        (QPalette.ColorRole.ToolTipBase, SURFACE), (QPalette.ColorRole.ToolTipText, TEXT)):
        p.setColor(role, QColor(color))
    return p


_QSS = """
QMainWindow, #Root { background: @BG; }
QWidget { color: @TEXT; }
QLabel { background: transparent; }
QLabel[tone="muted"] { color: @TEXT_2; }
QLabel[tone="faint"] { color: @TEXT_3; }

#Sidebar { background: @SIDEBAR; border-right: 1px solid @BORDER; }
#Separator { background: @BORDER; max-height: 1px; min-height: 1px; border: none; }
#NavButton {
    text-align: left; padding: 8px 10px; border: none; border-radius: 6px;
    color: @TEXT_2; background: transparent;
}
#NavButton:hover { background: @SURFACE_HOVER; color: @TEXT; }
#NavButton:checked { background: @SURFACE_HOVER; color: @TEXT; }
#Logo { background: @ACCENT_BG; border: 1px solid #1f7a52; border-radius: 7px; }

#Card { background: @SURFACE; border: 1px solid @BORDER; border-radius: 8px; }
#CardHeader { border-bottom: 1px solid @BORDER; }
#Pill { background: @SURFACE; border: 1px solid @BORDER; border-radius: 6px; }
#IconBox { background: @SURFACE_HOVER; border: 1px solid @BORDER; border-radius: 8px; }
#Row { border-bottom: 1px solid @BORDER; }
#Row:hover { background: @SURFACE_HOVER; }

#DropZone { background: @SURFACE; border: 1px dashed @BORDER_STRONG; border-radius: 8px; }
#DropZone[active="true"] { background: #17241e; border: 1px dashed @ACCENT; }

QLineEdit, QComboBox, QDoubleSpinBox {
    background: @INPUT; border: 1px solid @BORDER_STRONG; border-radius: 6px;
    padding: 6px 10px; min-height: 20px; color: @TEXT;
    selection-background-color: @ACCENT_BG; selection-color: @TEXT;
}
QLineEdit:hover, QComboBox:hover, QDoubleSpinBox:hover { border-color: #4a4a4a; }
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus { border-color: #5a5a5a; }
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button { width: 0; border: none; }
QComboBox { combobox-popup: 0; padding-right: 28px; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; width: 26px; border: none; }
QComboBox::down-arrow { image: url("@CHEVRON"); width: 14px; height: 14px; }
QComboBox QAbstractItemView {
    background: @SURFACE; border: 1px solid @BORDER; border-radius: 6px; padding: 4px;
    outline: 0; selection-background-color: @SURFACE_HOVER; selection-color: @TEXT;
}
QComboBox QAbstractItemView::item { min-height: 28px; padding: 0 8px; border-radius: 4px; }

QPushButton {
    background: #242424; border: 1px solid #363636; border-radius: 6px;
    padding: 6px 12px; color: @TEXT;
}
QPushButton:hover { background: #2c2c2c; border-color: #454545; }
QPushButton:pressed { background: #202020; }
QPushButton:disabled { color: @TEXT_3; background: @SURFACE; border-color: @BORDER; }
QPushButton[variant="primary"] { background: @ACCENT_BG; border: 1px solid #1f9e66; color: #ffffff; }
QPushButton[variant="primary"]:hover { background: #007a48; border-color: @ACCENT; }
QPushButton[variant="danger"] { background: #3d1719; border: 1px solid #7a2a2e; color: #ff9592; }
QPushButton[variant="danger"]:hover { background: #4c1b1e; border-color: @DANGER; }
QPushButton[variant="ghost"] { background: transparent; border: none; color: @TEXT_2; padding: 4px 8px; }
QPushButton[variant="ghost"]:hover { color: @TEXT; background: @SURFACE_HOVER; }

QCheckBox { spacing: 10px; background: transparent; color: @TEXT; }
QCheckBox:disabled { color: @TEXT_3; }
QCheckBox::indicator {
    width: 16px; height: 16px; border: 1px solid @BORDER_STRONG; border-radius: 4px; background: @INPUT;
}
QCheckBox::indicator:hover { border-color: #5a5a5a; }
QCheckBox::indicator:checked { background: @ACCENT_BG; border-color: @ACCENT; image: url("@CHECK"); }
QCheckBox::indicator:indeterminate { background: @ACCENT_BG; border-color: @ACCENT; image: url("@MINUS"); }
QCheckBox::indicator:disabled { background: @SURFACE; border-color: @BORDER; }

QTableView {
    background: @SURFACE; border: none; outline: 0;
    selection-background-color: @SURFACE_HOVER; selection-color: @TEXT;
}
QTableView::item { border-bottom: 1px solid @BORDER; padding: 0 12px; }
QTableView::item:hover { background: #202020; }
QTableView::item:selected { background: @SURFACE_HOVER; color: @TEXT; }
QHeaderView { background: @SURFACE; border: none; }
QHeaderView::section {
    background: @SURFACE; color: @TEXT_3; border: none; border-bottom: 1px solid @BORDER;
    padding: 0 12px; height: 36px;
    font-family: "JetBrains Mono", "SF Mono", "Menlo", "Consolas", monospace; font-size: 10px;
}
QTableCornerButton::section { background: @SURFACE; border: none; }

QSplitter::handle { background: transparent; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle { background: @BORDER_STRONG; border-radius: 3px; min-height: 24px; min-width: 24px; }
QScrollBar::handle:hover { background: #4a4a4a; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }

QToolTip { background: @SURFACE; color: @TEXT; border: 1px solid @BORDER; border-radius: 4px; padding: 4px 8px; }
QMessageBox { background: @SURFACE; }
QMessageBox QLabel { color: @TEXT; }
"""


def stylesheet() -> str:
    values = {k: v for k, v in globals().items() if k.isupper() and isinstance(v, str)}
    values["CHEVRON"] = (ASSETS / "chevron-down.svg").as_posix()
    values["CHECK"] = (ASSETS / "check.svg").as_posix()
    values["MINUS"] = (ASSETS / "minus.svg").as_posix()
    qss = _QSS
    # Las claves más largas primero para que @TEXT no pise a @TEXT_2
    for k in sorted(values, key=len, reverse=True):
        qss = qss.replace("@" + k, values[k])
    return qss
