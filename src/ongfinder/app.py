import sys

from PySide6.QtWidgets import QApplication

from ongfinder.ui.main_window import MainWindow


def run() -> None:
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
