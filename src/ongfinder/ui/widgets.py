"""Piezas reutilizables de la interfaz: tarjetas, etiquetas, badges y estados vacíos."""
from collections.abc import Callable

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QFrame, QHBoxLayout, QHeaderView,
                               QLabel, QMessageBox, QStyle, QStyledItemDelegate, QStyleOptionViewItem,
                               QTableWidget, QVBoxLayout, QWidget)

from ongfinder.ui import icons, theme


def label(text: str, size: int = 13, tone: str | None = None, mono: bool = False,
          weight: QFont.Weight = QFont.Weight.Normal) -> QLabel:
    """Etiqueta de texto. Con mono=True se muestra en mayúsculas y monoespaciada, como en Supabase."""
    lbl = QLabel(text.upper() if mono else text)
    lbl.setFont(theme.font(size, weight, mono=mono, spacing=1.2 if mono else 0.0))
    if tone:
        lbl.setProperty("tone", tone)
    return lbl


def separator() -> QFrame:
    line = QFrame()
    line.setObjectName("Separator")
    return line


def error(parent: QWidget, e: Exception) -> None:
    QMessageBox.critical(parent, "Error", str(e))


def page_header(title: str, subtitle: str, right: QWidget | None = None) -> QHBoxLayout:
    texts = QVBoxLayout()
    texts.setSpacing(4)
    texts.addWidget(label(title, 24, weight=QFont.Weight.Medium))
    texts.addWidget(label(subtitle, 13, tone="muted"))
    row = QHBoxLayout()
    row.addLayout(texts)
    row.addStretch()
    if right:
        row.addWidget(right, 0, Qt.AlignmentFlag.AlignTop)
    return row


class Card(QFrame):
    """Panel con borde. Si lleva título, tiene una cabecera separada; el contenido va en `body`."""

    def __init__(self, title: str | None = None, extra: QWidget | None = None, padding: int = 0):
        super().__init__()
        self.setObjectName("Card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(1, 1, 1, 1)
        lay.setSpacing(0)
        if title:
            head = QFrame()
            head.setObjectName("CardHeader")
            head.setFixedHeight(44)
            hl = QHBoxLayout(head)
            hl.setContentsMargins(16, 0, 12, 0)
            hl.addWidget(label(title, 11, tone="muted", mono=True))
            hl.addStretch()
            if extra:
                hl.addWidget(extra)
            lay.addWidget(head)
        self.body = QVBoxLayout()
        self.body.setContentsMargins(padding, padding, padding, padding)
        self.body.setSpacing(0)
        lay.addLayout(self.body, 1)


class StatCard(Card):
    def __init__(self, title: str, value: str = "—"):
        super().__init__(padding=18)
        self.body.setSpacing(10)
        self.body.addWidget(label(title, 11, tone="muted", mono=True))
        self.value = label(value, 26, weight=QFont.Weight.Light)
        self.body.addWidget(self.value)

    def set_value(self, value) -> None:
        self.value.setText(str(value))


class StatusPill(QFrame):
    """Indicador del estado de la conexión, como el de CPU/Disk/RAM de Supabase."""

    def __init__(self):
        super().__init__()
        self.setObjectName("Pill")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 7, 12, 7)
        lay.setSpacing(8)
        self.dot = QLabel()
        self.dot.setFixedSize(8, 8)
        self.text = label("Conectando…", 12, tone="muted", mono=False)
        self.text.setFont(theme.font(12, mono=True))
        lay.addWidget(self.dot)
        lay.addWidget(self.text)
        self._set_dot(theme.WARNING)

    def _set_dot(self, color: str) -> None:
        self.dot.setStyleSheet(f"background: {color}; border-radius: 4px;")

    def set_ok(self, text: str) -> None:
        self._set_dot(theme.ACCENT)
        self.text.setText(text)

    def set_error(self, text: str) -> None:
        self._set_dot(theme.DANGER)
        self.text.setText(text)


class EmptyState(QWidget):
    def __init__(self, icon_name: str, title: str, subtitle: str):
        super().__init__()
        box = QLabel()
        box.setObjectName("IconBox")
        box.setFixedSize(44, 44)
        box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.setPixmap(icons.pixmap(icon_name, theme.TEXT_2, 20))
        lay = QVBoxLayout(self)
        lay.addStretch()
        lay.addWidget(box, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(8)
        for w in (label(title, 14, weight=QFont.Weight.Medium), label(subtitle, 13, tone="muted")):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            w.setWordWrap(True)
            lay.addWidget(w)
        lay.addStretch()


class BadgeDelegate(QStyledItemDelegate):
    """Pinta el texto de la celda como una etiqueta redondeada del color que devuelva `color_for`."""

    def __init__(self, color_for: Callable[[str], str], parent=None):
        super().__init__(parent)
        self._color_for = color_for
        self._font = theme.font(10, QFont.Weight.Medium, mono=True, spacing=0.8)

    def paint(self, painter: QPainter, option, index) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text, opt.text = opt.text, ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        if not text:
            return
        color = QColor(self._color_for(text))
        bg, border = QColor(color), QColor(color)
        bg.setAlphaF(0.12)
        border.setAlphaF(0.4)
        tag = text.upper()
        h = 20
        w = QFontMetrics(self._font).horizontalAdvance(tag) + 18
        r = QRectF(opt.rect.left() + 12, opt.rect.center().y() - h / 2 + 1, w, h)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(border, 1))
        painter.setBrush(bg)
        painter.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), h / 2, h / 2)
        painter.setPen(color)
        painter.setFont(self._font)
        painter.drawText(r, Qt.AlignmentFlag.AlignCenter, tag)
        painter.restore()

    def sizeHint(self, option, index) -> QSize:
        s = super().sizeHint(option, index)
        return QSize(s.width() + 32, s.height())


def make_table(headers: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels([h.upper() for h in headers])
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.setShowGrid(False)
    t.setWordWrap(False)
    t.setFrameShape(QFrame.Shape.NoFrame)
    t.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(44)
    h = t.horizontalHeader()
    h.setFont(theme.font(10, QFont.Weight.Medium, mono=True, spacing=1.0))
    h.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    h.setHighlightSections(False)
    h.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    h.setStretchLastSection(True)
    return t
