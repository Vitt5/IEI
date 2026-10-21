from pathlib import Path

from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QPushButton,
                               QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from PySide6.QtCore import Qt

from ongfinder import config
from ongfinder.db import repository
from ongfinder.db.connection import init_db
from ongfinder.extractors import load_records
from ongfinder.ui.map_widget import MapWidget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ONG Finder")
        self.resize(1200, 700)
        self.centro: tuple[float, float] | None = None

        self.ambito = QComboBox()
        self.texto = QLineEdit(placeholderText="Buscar por nombre, descripción o municipio")
        self.radio = QDoubleSpinBox(maximum=5000, value=50, suffix=" km")
        self.lbl_centro = QLabel("Punto: (clic en el mapa)")
        btn_buscar = QPushButton("Buscar")
        btn_limpiar = QPushButton("Quitar punto")
        btn_import = QPushButton("Importar fichero…")
        btn_buscar.clicked.connect(self.buscar)
        btn_limpiar.clicked.connect(self._quitar_centro)
        btn_import.clicked.connect(self.importar)
        self.texto.returnPressed.connect(self.buscar)

        top = QHBoxLayout()
        for w in (QLabel("Ámbito:"), self.ambito, self.texto, QLabel("Radio:"), self.radio,
                  self.lbl_centro, btn_limpiar, btn_buscar, btn_import):
            top.addWidget(w)
        top.setStretchFactor(self.texto, 1)

        self.tabla = QTableWidget(0, 5)
        self.tabla.setHorizontalHeaderLabels(["Nombre", "Ámbito", "Municipio", "Web", "Dist. km"])
        self.tabla.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tabla.horizontalHeader().setStretchLastSection(True)
        self.mapa = MapWidget()
        self.mapa.clicked.connect(self._on_map_click)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.tabla)
        split.addWidget(self.mapa)
        split.setSizes([500, 700])

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.addLayout(top)
        lay.addWidget(split)
        self.setCentralWidget(central)

        self._cargar_ambitos()

    def _error(self, e: Exception):
        QMessageBox.critical(self, "Error", str(e))

    def _cargar_ambitos(self):
        try:
            init_db()
            ambitos = repository.list_ambitos()
        except Exception as e:
            self._error(e)
            return
        self.ambito.clear()
        self.ambito.addItem("Todos", None)
        for a in ambitos:
            self.ambito.addItem(a, a)

    def _on_map_click(self, lat, lon):
        self.centro = (lat, lon)
        self.lbl_centro.setText(f"Punto: {lat:.4f}, {lon:.4f}")

    def _quitar_centro(self):
        self.centro = None
        self.lbl_centro.setText("Punto: (clic en el mapa)")

    def buscar(self):
        try:
            ongs = repository.search(self.ambito.currentData(), self.texto.text().strip() or None,
                                     self.centro, self.radio.value() if self.centro else None)
        except Exception as e:
            self._error(e)
            return
        self.tabla.setRowCount(len(ongs))
        for i, o in enumerate(ongs):
            dist = "" if o.distancia_km is None else f"{o.distancia_km:.1f}"
            for j, v in enumerate((o.nombre, o.ambito, o.municipio, o.web, dist)):
                self.tabla.setItem(i, j, QTableWidgetItem(v))
        self.mapa.set_ongs(ongs)

    def importar(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Importar JSON de entidades", str(config.DATA_DIR / "extraidos"),
                                                "JSON extraído (*.json)")
        try:
            total = sum(repository.upsert_records(load_records(Path(f))) for f in files)
        except Exception as e:
            self._error(e)
            return
        if files:
            QMessageBox.information(self, "Importación", f"{total} ONG importadas.")
            self._cargar_ambitos()
            self.buscar()
