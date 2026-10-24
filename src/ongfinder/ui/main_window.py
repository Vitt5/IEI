from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import QRegularExpression, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QRegularExpressionValidator
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
                               QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListView,
                               QMainWindow, QMessageBox, QPushButton, QSplitter, QStackedWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from ongfinder import config
from ongfinder.db import repository
from ongfinder.db.connection import init_db
from ongfinder.extractors.fuentes import (FUENTES, MODO_COMPLETAS, MODO_EJEMPLOS, MODO_MUESTRAS,
                                        get_modo, set_modo)
from ongfinder.models import AMBITOS
from ongfinder.services.carga import cargar_fichero, cargar_fuente
from ongfinder.ui import icons, theme
from ongfinder.ui.map_widget import MapWidget
from ongfinder.ui.widgets import (BadgeDelegate, Card, EmptyState, StatCard, StatusPill, error, label,
                                  make_table, page_header, separator)

SUFIJOS = (".csv", ".json", ".xml")


def _button(text: str, icon_name: str | None = None, variant: str | None = None) -> QPushButton:
    b = QPushButton(text)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if icon_name:
        color = "#ffffff" if variant == "primary" else theme.TEXT_2
        b.setIcon(icons.icon(icon_name, color, 15))
    if variant:
        b.setProperty("variant", variant)
    return b


class Sidebar(QFrame):
    navigate = Signal(int)

    def __init__(self, items: list[tuple[str, str]]):
        super().__init__()
        self.setObjectName("Sidebar")
        self.setFixedWidth(232)

        logo = QLabel()
        logo.setObjectName("Logo")
        logo.setFixedSize(28, 28)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setPixmap(icons.pixmap("heart", theme.ACCENT, 16))
        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 0, 0)
        brand.setSpacing(10)
        brand.addWidget(logo)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label("ONG Finder", 14, weight=QFont.Weight.Medium))
        names.addWidget(label("Proyecto IEI", 11, tone="faint", mono=True))
        brand.addLayout(names)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 16, 10, 16)
        lay.setSpacing(2)
        lay.addLayout(brand)
        lay.addSpacing(14)
        lay.addWidget(separator())
        lay.addSpacing(8)

        self._group = QButtonGroup(self)
        for i, (text, icon_name) in enumerate(items):
            b = QPushButton(f"  {text}")
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFont(theme.font(14))
            b.setIcon(icons.icon(icon_name, theme.TEXT_2, 18, checked_color=theme.TEXT))
            b.setChecked(i == 0)
            self._group.addButton(b, i)
            lay.addWidget(b)
        self._group.idClicked.connect(self.navigate)

        lay.addStretch()
        lay.addWidget(separator())
        lay.addSpacing(10)
        foot = label("v0.1 · PySide6 + Neon", 11, tone="faint", mono=True)
        foot.setContentsMargins(8, 0, 0, 0)
        lay.addWidget(foot)

    def select(self, i: int) -> None:
        self._group.button(i).setChecked(True)
        self.navigate.emit(i)


class ExplorePage(QWidget):
    def __init__(self):
        super().__init__()
        self.centro: tuple[float, float] | None = None
        self._ongs = []

        self.status = StatusPill()

        self.st_total = StatCard("Total ONG")
        self.st_ambitos = StatCard("Tipos")
        self.st_result = StatCard("Resultados")
        self.st_punto = StatCard("Punto seleccionado")
        stats = QHBoxLayout()
        stats.setSpacing(16)
        for card in (self.st_total, self.st_ambitos, self.st_result, self.st_punto):
            stats.addWidget(card, 1)

        self.texto = QLineEdit(placeholderText="Buscar por nombre, descripción o localidad")
        self.texto.addAction(icons.icon("search", theme.TEXT_3), QLineEdit.ActionPosition.LeadingPosition)
        self.texto.setClearButtonEnabled(True)
        self.texto.returnPressed.connect(self.buscar)
        self.ambito = QComboBox()
        self.ambito.setView(QListView())
        self.ambito.setMinimumWidth(200)
        self.ambito.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ambito.currentIndexChanged.connect(self.buscar)
        self.radio = QDoubleSpinBox()
        self.radio.setDecimals(0)
        self.radio.setRange(1, 5000)
        self.radio.setValue(50)
        self.radio.setSuffix(" km")
        # Sin NoButtons: con hoja de estilos, Qt 6 colapsa el editor. Las flechas se ocultan por QSS.
        self.radio.lineEdit().setTextMargins(10, 0, 10, 0)
        self.radio.setFixedWidth(92)
        self.radio.valueChanged.connect(self._radio_cambiado)
        self.radio.editingFinished.connect(self._buscar_si_centro)
        self.btn_quitar = _button("Quitar punto", "x")
        self.btn_quitar.setEnabled(False)
        self.btn_quitar.clicked.connect(self._quitar_centro)
        btn_buscar = _button("Buscar", "search", "primary")
        btn_buscar.clicked.connect(self.buscar)

        self.localidad = QLineEdit(placeholderText="Localidad")
        self.cp = QLineEdit(placeholderText="Cód. postal")
        self.cp.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,5}")))
        self.cp.setFixedWidth(130)
        self.provincia = QLineEdit(placeholderText="Provincia")
        for w in (self.localidad, self.cp, self.provincia):
            w.setClearButtonEnabled(True)
            w.returnPressed.connect(self.buscar)
        btn_cancelar = _button("Cancelar")
        btn_cancelar.clicked.connect(self._cancelar)

        filtros2 = QHBoxLayout()
        filtros2.setSpacing(8)
        filtros2.addWidget(self.localidad, 1)
        filtros2.addWidget(self.cp)
        filtros2.addWidget(self.provincia, 1)
        filtros2.addWidget(btn_cancelar)

        filtros = QHBoxLayout()
        filtros.setSpacing(8)
        filtros.addWidget(self.texto, 1)
        filtros.addWidget(self.ambito)
        filtros.addSpacing(8)
        filtros.addWidget(label("Radio", 11, tone="faint", mono=True))
        filtros.addWidget(self.radio)
        filtros.addSpacing(8)
        filtros.addWidget(self.btn_quitar)
        filtros.addWidget(btn_buscar)

        self.tabla = make_table(["Nombre", "Ámbito", "Localidad", "Web", "Distancia"])
        self.tabla.setItemDelegateForColumn(1, BadgeDelegate(theme.ambito_color, self.tabla))
        h = self.tabla.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        h.setStretchLastSection(False)
        for col, w in ((1, 200), (2, 110), (3, 130), (4, 90)):
            self.tabla.setColumnWidth(col, w)
        self.tabla.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tabla.itemSelectionChanged.connect(self._fila_seleccionada)
        self.tabla.cellDoubleClicked.connect(self._abrir_web)
        self.resultados = QStackedWidget()
        self.resultados.addWidget(self.tabla)
        self.resultados.addWidget(EmptyState("search", "Sin resultados",
                                             "Prueba con otros filtros o pulsa Cancelar para verlas todas."))
        self.lbl_count = label("0", 11, tone="faint", mono=True)
        tabla_card = Card("Resultados", self.lbl_count)
        tabla_card.body.addWidget(self.resultados)

        self.mapa = MapWidget()
        self.mapa.clicked.connect(self._on_map_click)
        self.mapa.marker_clicked.connect(self._marcador_pulsado)
        mapa_card = Card("Mapa", label("Clic para fijar un punto", 12, tone="faint"))
        mapa_card.body.addWidget(self.mapa)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setHandleWidth(16)
        split.setChildrenCollapsible(False)
        split.addWidget(tabla_card)
        split.addWidget(mapa_card)
        split.setSizes([680, 520])

        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(20)
        lay.addLayout(page_header("Buscador de ONGD", "Busca por localidad, código postal, provincia, tipo, texto o distancia en el mapa.",
                                  self.status))
        lay.addLayout(stats)
        filtros_box = QVBoxLayout()
        filtros_box.setSpacing(8)
        filtros_box.addLayout(filtros)
        filtros_box.addLayout(filtros2)
        lay.addLayout(filtros_box)
        lay.addWidget(split, 1)

    def reload(self) -> None:
        init_db()
        ambitos = repository.list_ambitos()
        total = repository.count()
        theme.register_ambitos([AMBITOS[a] for a in ambitos])

        actual = self.ambito.currentData()
        self.ambito.blockSignals(True)
        self.ambito.clear()
        self.ambito.addItem("Todos los ámbitos", None)
        for a in ambitos:
            self.ambito.addItem(icons.dot(theme.ambito_color(AMBITOS[a])), AMBITOS[a], a)
        self.ambito.setCurrentIndex(max(self.ambito.findData(actual), 0) if actual else 0)
        self.ambito.blockSignals(False)

        self.st_total.set_value(total)
        self.st_ambitos.set_value(len(ambitos))
        db = urlparse(config.DATABASE_URL).path.lstrip("/") or "postgres"
        self.status.set_ok(f"{db} · {total} ONG")
        self.buscar()

    def buscar(self) -> None:
        try:
            ongs = repository.search(self.ambito.currentData(), self.texto.text().strip() or None,
                                     self.centro, self.radio.value() if self.centro else None,
                                     localidad=self.localidad.text().strip() or None,
                                     codigo_postal=self.cp.text().strip() or None,
                                     provincia=self.provincia.text().strip() or None)
        except Exception as e:
            error(self, e)
            return
        self._mostrar(ongs)

    def _mostrar(self, ongs) -> None:
        self._ongs = ongs
        mono = theme.font(12, mono=True)
        self.tabla.clearSelection()
        self.tabla.setRowCount(len(ongs))
        for i, o in enumerate(ongs):
            web = o.url.removeprefix("https://").removeprefix("http://").removeprefix("www.").rstrip("/")
            dist = "—" if o.distancia_km is None else f"{o.distancia_km:,.1f} km"
            for j, v in enumerate((o.nombre, AMBITOS.get(o.ambito, o.ambito), o.localidad.nombre, web or "—", dist)):
                it = QTableWidgetItem(v)
                if j == 0:
                    it.setToolTip(o.descripcion or o.nombre)
                if j >= 2:
                    it.setForeground(QColor(theme.TEXT_2))
                if j == 3 and o.url:
                    it.setToolTip(f"Doble clic para abrir {o.url}")
                if j == 4:
                    it.setFont(mono)
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabla.setItem(i, j, it)
        self.tabla.setColumnHidden(4, self.centro is None)
        self.resultados.setCurrentIndex(0 if ongs else 1)
        self.lbl_count.setText(f"{len(ongs)} ONG")
        self.st_result.set_value(len(ongs))
        self.mapa.set_ongs(ongs, fit=self.centro is None)

    def _fila_seleccionada(self) -> None:
        rows = self.tabla.selectionModel().selectedRows()
        if rows:
            self.mapa.focus(rows[0].row())

    def _marcador_pulsado(self, i: int) -> None:
        # Selecciona la fila sin volver a mover el mapa (el marcador ya está a la vista)
        self.tabla.blockSignals(True)
        self.tabla.selectRow(i)
        self.tabla.blockSignals(False)
        self.tabla.scrollToItem(self.tabla.item(i, 0))

    def _abrir_web(self, row: int, col: int) -> None:
        if col == 3 and self._ongs[row].url:
            QDesktopServices.openUrl(QUrl(self._ongs[row].url))

    def _on_map_click(self, lat: float, lon: float) -> None:
        self.centro = (lat, lon)
        self.st_punto.set_value(f"{lat:.3f}, {lon:.3f}")
        self.btn_quitar.setEnabled(True)
        self.mapa.set_center(lat, lon, self.radio.value())
        self.buscar()

    def _radio_cambiado(self, km: float) -> None:
        if self.centro:
            self.mapa.set_center(*self.centro, km)

    def _buscar_si_centro(self) -> None:
        if self.centro:
            self.buscar()

    def _cancelar(self) -> None:
        """Vacía todos los filtros y vuelve a mostrar todas las ONG."""
        for w in (self.texto, self.localidad, self.cp, self.provincia):
            w.clear()
        self.ambito.blockSignals(True)
        self.ambito.setCurrentIndex(0)
        self.ambito.blockSignals(False)
        if self.centro:
            self._quitar_centro()  # ya relanza la búsqueda
        else:
            self.buscar()

    def _quitar_centro(self) -> None:
        self.centro = None
        self.st_punto.set_value("—")
        self.btn_quitar.setEnabled(False)
        self.mapa.clear_center()
        self.buscar()


class DropZone(QFrame):
    files_selected = Signal(list)

    def __init__(self):
        super().__init__()
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(200)

        box = QLabel()
        box.setObjectName("IconBox")
        box.setFixedSize(44, 44)
        box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.setPixmap(icons.pixmap("upload", theme.TEXT_2, 20))
        btn = _button("Seleccionar ficheros", "file")
        btn.clicked.connect(self._elegir)

        lay = QVBoxLayout(self)
        lay.setSpacing(6)
        lay.addStretch()
        lay.addWidget(box, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(8)
        for w in (label("Arrastra aquí tus ficheros", 15, weight=QFont.Weight.Medium),
                  label("CSV, JSON o XML · las ONG que ya existen (mismo nombre, localidad y ámbito) se actualizan",
                        13, tone="muted")):
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            w.setWordWrap(True)
            lay.addWidget(w)
        lay.addSpacing(10)
        lay.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch()

    def _elegir(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Importar ONG", str(config.DATA_DIR),
                                                "Datos (*.csv *.json *.xml)")
        if files:
            self.files_selected.emit(files)

    def _rutas(self, event) -> list[str]:
        return [u.toLocalFile() for u in event.mimeData().urls()
                if u.isLocalFile() and u.toLocalFile().lower().endswith(SUFIJOS)]

    def _set_active(self, active: bool) -> None:
        self.setProperty("active", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event):
        if self._rutas(event):
            event.acceptProposedAction()
            self._set_active(True)

    def dragLeaveEvent(self, event):
        self._set_active(False)

    def dropEvent(self, event):
        self._set_active(False)
        if files := self._rutas(event):
            event.acceptProposedAction()
            self.files_selected.emit(files)


class ImportPage(QWidget):
    imported = Signal()

    def __init__(self):
        super().__init__()
        self.status = StatusPill()
        self.status.set_ok("Listo para importar")

        self.drop = DropZone()
        self.drop.files_selected.connect(self.importar)
        self.drop.setMinimumHeight(150)

        self.chk_todas = QCheckBox("Seleccionar todas")
        self.chk_todas.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_todas.clicked.connect(self._marcar_todas)
        fuentes = Card("Fuentes", self.chk_todas)

        modo_bar = QHBoxLayout()
        modo_bar.setContentsMargins(16, 12, 16, 6)
        modo_bar.setSpacing(10)
        lbl_modo = label("Conjunto de datos:", 12, tone="muted", weight=QFont.Weight.Medium)
        self.combo_modo = QComboBox()
        self.combo_modo.addItem("Muestra representativa (5 registros reales)", MODO_MUESTRAS)
        self.combo_modo.addItem("Fuentes completas (archivos originales)", MODO_COMPLETAS)
        self.combo_modo.addItem("Ficheros sintéticos de ejemplo", MODO_EJEMPLOS)
        self.combo_modo.currentIndexChanged.connect(self._cambiar_modo)
        modo_bar.addWidget(lbl_modo)
        modo_bar.addWidget(self.combo_modo, 1)
        fuentes.body.addLayout(modo_bar)

        self._fuentes_rows_layout = QVBoxLayout()
        self._fuentes_rows_layout.setContentsMargins(0, 0, 0, 0)
        self._fuentes_rows_layout.setSpacing(0)
        fuentes.body.addLayout(self._fuentes_rows_layout)

        self._checks: dict[str, QCheckBox] = {}
        self._reconstruir_filas_fuentes()

        btn_cancelar = _button("Cancelar")
        btn_cancelar.clicked.connect(lambda: self._marcar(False))
        btn_cargar = _button("Cargar", "upload", "primary")
        btn_cargar.clicked.connect(self._cargar_fuentes)
        btn_borrar = _button("Borrar almacén de datos", variant="danger")
        btn_borrar.clicked.connect(self._borrar_almacen)
        acciones = QHBoxLayout()
        acciones.setContentsMargins(16, 12, 12, 12)
        acciones.setSpacing(8)
        acciones.addWidget(btn_borrar)
        acciones.addStretch()
        acciones.addWidget(btn_cancelar)
        acciones.addWidget(btn_cargar)
        fuentes.body.addLayout(acciones)

        ejemplos_files = sorted(p for p in config.EJEMPLOS_DIR.iterdir() if p.suffix.lower() in SUFIJOS)
        btn_todos = _button("Importar todos", variant="ghost")
        btn_todos.clicked.connect(lambda: self.importar([str(p) for p in ejemplos_files]))
        ejemplos = Card("Datos de ejemplo", btn_todos)
        for p in ejemplos_files:
            ejemplos.body.addWidget(self._fila_ejemplo(p))
        ejemplos.body.addStretch()

        self.historial = make_table(["Fuente", "Cargadas", "Reparadas", "Rechazadas", "Hora"])
        self.historial.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.historial.horizontalHeader().setStretchLastSection(False)
        for col, w in ((1, 90), (2, 90), (3, 100), (4, 90)):
            self.historial.setColumnWidth(col, w)
        self.hist_stack = QStackedWidget()
        self.hist_stack.addWidget(self.historial)
        self.hist_stack.addWidget(EmptyState("inbox", "Sin importaciones",
                                             "Los ficheros que importes en esta sesión aparecerán aquí."))
        self.hist_stack.setCurrentIndex(1)
        hist = Card("Resultados de la carga")
        hist.body.addWidget(self.hist_stack)

        bottom = QHBoxLayout()
        bottom.setSpacing(16)
        bottom.addWidget(ejemplos, 2)
        bottom.addWidget(hist, 3)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(20)
        lay.addLayout(page_header("Carga del almacén de datos", "Elige las fuentes a cargar o importa ficheros CSV, JSON o XML.",
                                  self.status))
        top = QHBoxLayout()
        top.setSpacing(16)
        top.addWidget(fuentes, 3)
        top.addWidget(self.drop, 2)
        lay.addLayout(top)
        lay.addLayout(bottom, 1)

    def _cambiar_modo(self, index: int) -> None:
        modo = self.combo_modo.itemData(index)
        set_modo(modo)
        self._reconstruir_filas_fuentes()
        self.status.set_ok(f"Activo: {self.combo_modo.currentText()}")

    def _reconstruir_filas_fuentes(self) -> None:
        while self._fuentes_rows_layout.count():
            item = self._fuentes_rows_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._checks.clear()
        for nombre, (clave, path) in FUENTES.items():
            self._fuentes_rows_layout.addWidget(self._fila_fuente(nombre, clave, path))
        self._sync_todas()

    def _fila_fuente(self, nombre: str, clave: str | None, path: Path) -> QFrame:
        row = QFrame()
        row.setObjectName("Row")
        row.setFixedHeight(48)
        cb = QCheckBox(nombre)
        cb.setCursor(Qt.CursorShape.PointingHandCursor)
        cb.toggled.connect(self._sync_todas)
        existe = path.exists()
        cb.setEnabled(existe)
        self._checks[nombre] = cb
        lay = QHBoxLayout(row)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.addWidget(cb)
        lay.addStretch()
        try:
            rel = path.relative_to(config.DATA_DIR)
            info = str(rel).replace("\\", "/")
        except ValueError:
            info = path.name
        if not existe:
            info = f"falta {info}"
        lay.addWidget(label(info, 11, tone="faint", mono=True))
        return row

    def _marcar(self, valor: bool) -> None:
        for cb in self._checks.values():
            if cb.isEnabled():
                cb.setChecked(valor)

    def _marcar_todas(self) -> None:
        activas = [cb for cb in self._checks.values() if cb.isEnabled()]
        self._marcar(not all(cb.isChecked() for cb in activas))

    def _sync_todas(self) -> None:
        marcadas = sum(cb.isChecked() for cb in self._checks.values())
        activas = sum(cb.isEnabled() for cb in self._checks.values())
        if marcadas == 0:
            self.chk_todas.setCheckState(Qt.CheckState.Unchecked)
        elif marcadas == activas:
            self.chk_todas.setCheckState(Qt.CheckState.Checked)
        else:
            self.chk_todas.setCheckState(Qt.CheckState.PartiallyChecked)

    def _cargar_fuentes(self) -> None:
        nombres = [n for n, cb in self._checks.items() if cb.isChecked()]
        if not nombres:
            self.status.set_error("Selecciona al menos una fuente")
            return
        self._ejecutar([(n, lambda n=n: cargar_fuente(n)) for n in nombres])

    def _borrar_almacen(self) -> None:
        resp = QMessageBox.warning(self, "Borrar almacén de datos",
                                   "Se borrarán todas las ONG de la base de datos. Esta acción no se puede deshacer.\n\n¿Continuar?",
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                   QMessageBox.StandardButton.No)
        if resp != QMessageBox.StandardButton.Yes:
            return
        try:
            repository.vaciar_almacen()
        except Exception as e:
            self.status.set_error("Error al borrar")
            error(self, e)
            return
        self.status.set_ok("Almacén de datos vacío")
        self.imported.emit()

    def _fila_ejemplo(self, path: Path) -> QFrame:
        row = QFrame()
        row.setObjectName("Row")
        row.setFixedHeight(52)
        ic = QLabel()
        ic.setPixmap(icons.pixmap("file", theme.TEXT_2, 16))
        btn = _button("Importar")
        btn.clicked.connect(lambda: self.importar([str(path)]))
        lay = QHBoxLayout(row)
        lay.setContentsMargins(16, 0, 12, 0)
        lay.setSpacing(10)
        lay.addWidget(ic)
        lay.addWidget(label(path.name, 13))
        lay.addWidget(label(f"{path.stat().st_size / 1024:.1f} KB", 11, tone="faint", mono=True))
        lay.addStretch()
        lay.addWidget(btn)
        return row

    def importar(self, files: list[str]) -> None:
        self._ejecutar([(Path(f).name, lambda f=f: cargar_fichero(f)) for f in files])

    def _ejecutar(self, tareas: list) -> None:
        """Ejecuta cada carga (extractor -> almacén) y registra su informe ETL."""
        total, errores = 0, 0
        for etiqueta, tarea in tareas:
            try:
                informe = tarea()
            except Exception as e:
                errores += 1
                self.status.set_error(f"Error al importar {etiqueta}")
                error(self, e)
                continue
            self._registrar(informe)
            total += informe["cargados"]
        if not errores:
            self.status.set_ok(f"{total} ONG importadas")
        self.imported.emit()

    def _registrar(self, informe: dict) -> None:
        self.historial.insertRow(0)
        mono = theme.font(12, mono=True)
        valores = (informe["fuente"], str(informe["cargados"]), str(informe["reparados"]),
                   str(informe["rechazados"]), datetime.now().strftime("%H:%M:%S"))
        for j, v in enumerate(valores):
            it = QTableWidgetItem(v)
            if j >= 1:
                it.setFont(mono)
                it.setForeground(QColor(theme.TEXT_2))
            if j in (2, 3):
                motivos = informe.get("reparaciones_por_motivo" if j == 2 else "rechazos_por_motivo", {})
                if motivos:
                    it.setToolTip("\n".join(f"{n} · {m}" for m, n in motivos.items()))
            self.historial.setItem(0, j, it)
        self.hist_stack.setCurrentIndex(0)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ONG Finder")
        self.resize(1380, 880)
        self.setMinimumSize(1100, 700)

        self.sidebar = Sidebar([("Buscador", "search"), ("Administración", "database")])
        self.explorar = ExplorePage()
        self.importar = ImportPage()
        self.pages = QStackedWidget()
        self.pages.addWidget(self.explorar)
        self.pages.addWidget(self.importar)
        self.sidebar.navigate.connect(self.pages.setCurrentIndex)
        self.importar.imported.connect(self._recargar)

        root = QWidget()
        root.setObjectName("Root")
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.sidebar)
        lay.addWidget(self.pages, 1)
        self.setCentralWidget(root)

        # Se carga después de mostrar la ventana para que un error de conexión no impida abrirla
        QTimer.singleShot(0, self._recargar)

    def _recargar(self) -> None:
        try:
            self.explorar.reload()
        except Exception as e:
            self.explorar.status.set_error("Sin conexión")
            error(self, e)
