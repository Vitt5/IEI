import sys

from PySide6.QtWidgets import QApplication

from ongfinder.ui import theme
from ongfinder.ui.main_window import MainWindow


def run() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("ONG Finder")
    app.setStyle("Fusion")
    app.setPalette(theme.palette())
    app.setFont(theme.font(13))
    app.setStyleSheet(theme.stylesheet())
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
