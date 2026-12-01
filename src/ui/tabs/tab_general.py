"""
Pestaña 1: Fuentes y Parámetros.
Gestiona rutas con soporte Drag & Drop y períodos temporales (históricos y de evaluación).
"""

import os
import datetime
from pathlib import Path
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QSpinBox, QComboBox, QFileDialog, QMessageBox
)
from PyQt5.QtCore import Qt, pyqtSignal

from lib.enums import BASE_YEAR, CONSOLIDATED_MODE, CONSOLIDATED_REPORT_TYPES
from lib.paths import DataPaths
from src.widgets import PathDropLineEdit, CardFrame


class GeneralTabWidget(QWidget):
    """
    Componente que reúne la configuración de rutas de entrada/salida
    y los rangos temporales (históricos y de evaluación).
    """
    source_path_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        tab_layout = QVBoxLayout(self)
        tab_layout.setContentsMargins(12, 12, 12, 12)
        tab_layout.setSpacing(10)

        # =====================================================================
        # TARJETA 1: RUTAS DEL SISTEMA (DRAG & DROP)
        # =====================================================================
        paths_card = CardFrame()
        paths_card_layout = QVBoxLayout(paths_card)
        paths_card_layout.setContentsMargins(12, 10, 12, 10)
        paths_card_layout.setSpacing(8)

        paths_header_layout = QHBoxLayout()
        paths_title = QLabel("📁 Rutas de Archivos y Fuentes")
        paths_title.setProperty("class", "SectionTitle")

        paths_hint = QLabel("(Arrastre carpetas o archivos directamente a los campos)")
        paths_hint.setProperty("class", "MutedHint")

        paths_header_layout.addWidget(paths_title)
        paths_header_layout.addWidget(paths_hint)
        paths_header_layout.addStretch()
        paths_card_layout.addLayout(paths_header_layout)

        # Campo 1: Carpeta Fuentes CREG
        source_layout = QHBoxLayout()
        source_label = QLabel("Carpeta Fuentes CREG:")
        source_label.setProperty("class", "FieldLabel")
        source_label.setFixedWidth(160)

        default_source = ""
        self.source_entry = PathDropLineEdit(
            default_source,
            mode="folder",
            placeholder="📂 Arrastre la carpeta de fuentes CREG aquí o use Cambiar...",
        )
        self.source_entry.pathChanged.connect(self._on_source_path_modified)
        self.source_entry.textChanged.connect(self._on_source_path_modified)

        browse_source_btn = QPushButton("Cambiar")
        browse_source_btn.setProperty("class", "SecondaryBtn")
        browse_source_btn.setFixedWidth(90)
        browse_source_btn.clicked.connect(self._on_browse_source_clicked)

        open_source_btn = QPushButton("📁")
        open_source_btn.setProperty("class", "SecondaryBtn")
        open_source_btn.setToolTip("Abrir esta carpeta en el Explorador de Windows")
        open_source_btn.setFixedWidth(75)
        open_source_btn.clicked.connect(lambda: self.open_in_explorer(self.source_entry.text()))

        source_layout.addWidget(source_label)
        source_layout.addWidget(self.source_entry)
        source_layout.addWidget(browse_source_btn)
        source_layout.addWidget(open_source_btn)
        paths_card_layout.addLayout(source_layout)

        self.source_status_label = QLabel("")
        self.source_status_label.setProperty("class", "MutedHint")
        self.source_status_label.setWordWrap(True)
        paths_card_layout.addWidget(self.source_status_label)
        self._update_source_status()

        # Campo 2: Ruta Salida Excel
        path_layout = QHBoxLayout()
        path_label = QLabel("Ruta Salida (.xlsx):")
        path_label.setProperty("class", "FieldLabel")
        path_label.setFixedWidth(160)

        default_output = os.path.abspath("./exports/Reporte_Consolidado_INVA_INVTR_BRAFO.xlsx")
        self.path_entry = PathDropLineEdit(
            default_output,
            mode="file",
            filter_ext=[".xlsx", ".xls"],
            placeholder="📄 Arrastre el archivo Excel o defina la ruta de salida...",
        )

        browse_btn = QPushButton("Examinar")
        browse_btn.setProperty("class", "SecondaryBtn")
        browse_btn.setFixedWidth(90)
        browse_btn.clicked.connect(self._on_browse_output_clicked)

        open_output_dir_btn = QPushButton("📁")
        open_output_dir_btn.setProperty("class", "SecondaryBtn")
        open_output_dir_btn.setToolTip("Abrir la carpeta del reporte en el Explorador de Windows")
        open_output_dir_btn.setFixedWidth(75)
        open_output_dir_btn.clicked.connect(
            lambda: self.open_in_explorer(os.path.dirname(self.path_entry.text()))
        )

        path_layout.addWidget(path_label)
        path_layout.addWidget(self.path_entry)
        path_layout.addWidget(browse_btn)
        path_layout.addWidget(open_output_dir_btn)
        paths_card_layout.addLayout(path_layout)

        # Campo 3: Archivo Maestro UUCC
        uucc_layout = QHBoxLayout()
        uucc_label = QLabel("Archivo Maestro UUCC:")
        uucc_label.setProperty("class", "FieldLabel")
        uucc_label.setFixedWidth(160)

        default_uucc = os.path.join(default_source, "UUCC.xlsx") if default_source else ""
        self.uucc_entry = PathDropLineEdit(
            default_uucc,
            mode="file",
            filter_ext=[".xlsx", ".xls"],
            placeholder="📄 Arrastre el archivo maestro UUCC aquí o use Examinar...",
        )

        browse_uucc_btn = QPushButton("Examinar")
        browse_uucc_btn.setProperty("class", "SecondaryBtn")
        browse_uucc_btn.setFixedWidth(90)
        browse_uucc_btn.clicked.connect(self._on_browse_uucc_clicked)

        open_uucc_dir_btn = QPushButton("📁")
        open_uucc_dir_btn.setProperty("class", "SecondaryBtn")
        open_uucc_dir_btn.setToolTip("Abrir la carpeta del archivo UUCC en el Explorador de Windows")
        open_uucc_dir_btn.setFixedWidth(75)
        open_uucc_dir_btn.clicked.connect(
            lambda: self.open_in_explorer(os.path.dirname(self.uucc_entry.text()))
        )

        uucc_layout.addWidget(uucc_label)
        uucc_layout.addWidget(self.uucc_entry)
        uucc_layout.addWidget(browse_uucc_btn)
        uucc_layout.addWidget(open_uucc_dir_btn)
        paths_card_layout.addLayout(uucc_layout)

        tab_layout.addWidget(paths_card)

        # =====================================================================
        # TARJETA 2: PERÍODOS TEMPORALES
        # =====================================================================
        time_card = CardFrame()
        time_card_layout = QVBoxLayout(time_card)
        time_card_layout.setContentsMargins(14, 12, 14, 12)
        time_card_layout.setSpacing(10)

        time_title = QLabel("📅 Configuración de Períodos Temporales")
        time_title.setProperty("class", "SectionTitle")
        time_card_layout.addWidget(time_title)

        CURRENT_YEAR = datetime.date.today().year

        # Fila 1: Años Históricos (Base)
        hist_layout = QHBoxLayout()
        hist_layout.setSpacing(10)

        self.hist_enable_cb = QCheckBox("Modificar Años Históricos (Base):")
        self.hist_enable_cb.setProperty("class", "FieldLabel")
        self.hist_enable_cb.setChecked(False)
        self.hist_enable_cb.setToolTip(
            "Marque esta casilla si desea personalizar los años históricos de entrada. "
            "Por defecto abarca desde 2020 hasta el año actual."
        )

        self.hist_start = QSpinBox()
        self.hist_start.setRange(2010, CURRENT_YEAR + 5)
        self.hist_start.setValue(BASE_YEAR)
        self.hist_start.setFixedWidth(80)
        self.hist_start.setEnabled(False)

        self.hist_to_label = QLabel("hasta")
        self.hist_to_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.hist_end = QSpinBox()
        self.hist_end.setRange(2010, CURRENT_YEAR + 5)
        self.hist_end.setValue(CURRENT_YEAR)
        self.hist_end.setFixedWidth(80)
        self.hist_end.setEnabled(False)

        hist_hint = QLabel("(Por defecto: 2020 hasta año actual)")
        hist_hint.setProperty("class", "MutedHint")

        self.hist_enable_cb.toggled.connect(self._on_hist_enable_toggled)
        self.hist_start.valueChanged.connect(self._on_hist_start_changed)

        hist_layout.addWidget(self.hist_enable_cb)
        hist_layout.addWidget(self.hist_start)
        hist_layout.addWidget(self.hist_to_label)
        hist_layout.addWidget(self.hist_end)
        hist_layout.addWidget(hist_hint)
        hist_layout.addStretch()
        time_card_layout.addLayout(hist_layout)

        # Fila 2: Años a Validar (Salida)
        eval_layout = QHBoxLayout()
        eval_layout.setSpacing(10)

        eval_label_title = QLabel("Años a Validar (Salida):")
        eval_label_title.setProperty("class", "FieldLabel")
        eval_label_title.setFixedWidth(160)

        eval_mode_label = QLabel("Modo:")

        self.eval_mode_combo = QComboBox()
        self.eval_mode_combo.addItems(["📅 Año Único", "📆 Rango de Años"])
        self.eval_mode_combo.setFixedWidth(165)
        self.eval_mode_combo.currentIndexChanged.connect(self._on_eval_mode_changed)

        self.eval_start_label = QLabel("Año:")

        self.eval_start = QSpinBox()
        self.eval_start.setRange(BASE_YEAR, CURRENT_YEAR + 5)
        self.eval_start.setValue(CURRENT_YEAR)
        self.eval_start.setFixedWidth(80)
        self.eval_start.valueChanged.connect(self._on_eval_start_changed)

        self.eval_to_label = QLabel("hasta")
        self.eval_to_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.eval_to_label.setVisible(False)

        self.eval_end = QSpinBox()
        self.eval_end.setRange(BASE_YEAR, CURRENT_YEAR + 5)
        self.eval_end.setValue(CURRENT_YEAR)
        self.eval_end.setFixedWidth(80)
        self.eval_end.setVisible(False)

        eval_layout.addWidget(eval_label_title)
        eval_layout.addWidget(eval_mode_label)
        eval_layout.addWidget(self.eval_mode_combo)
        eval_layout.addSpacing(10)
        eval_layout.addWidget(self.eval_start_label)
        eval_layout.addWidget(self.eval_start)
        eval_layout.addWidget(self.eval_to_label)
        eval_layout.addWidget(self.eval_end)
        eval_layout.addStretch()
        time_card_layout.addLayout(eval_layout)

        tab_layout.addWidget(time_card)
        tab_layout.addStretch()

    # -------------------------------------------------------------------------
    # Métodos Internos y Auxiliares
    # -------------------------------------------------------------------------

    def _update_source_status(self, root: str = ""):
        """Muestra un semáforo simple con los libros requeridos por informe."""
        root = root or self.source_entry.text().strip()
        if not root or not os.path.isdir(root):
            self.source_status_label.setText(
                "Seleccione la carpeta raíz que contiene las subcarpetas "
                "<b>0. INVA</b>, <b>0. INVTR</b> y <b>0. BRAFO</b>."
            )
            return

        builders = {
            "INVA": DataPaths.get_inva_file_path,
            "INVTR": DataPaths.get_invtr_file_path,
            "BRAFO": DataPaths.get_brafo_file_path,
        }
        parts = []
        for report_type in CONSOLIDATED_REPORT_TYPES:
            try:
                path = builders[report_type](1)
                available = os.path.isfile(path)
            except (OSError, ValueError):
                available = False
            color = "#16A34A" if available else "#DC2626"
            icon = "✓" if available else "✗"
            parts.append(f"<span style='color:{color}'><b>{icon} {report_type}</b></span>")

        uucc_path = self.uucc_entry.text().strip()
        uucc_ok = bool(uucc_path) and os.path.isfile(uucc_path)
        uucc_color = "#16A34A" if uucc_ok else "#D97706"
        parts.append(
            f"<span style='color:{uucc_color}'><b>{'✓' if uucc_ok else '!'} UUCC</b></span>"
        )
        self.source_status_label.setText("Fuentes detectadas: " + " &nbsp; ".join(parts))

    def _on_source_path_modified(self, new_path: str):
        if new_path and os.path.exists(new_path):
            abs_root = os.path.abspath(new_path)
            DataPaths.set_root_path(abs_root)
            # Si el archivo UUCC apunta al default o a un UUCC.xlsx, actualizarlo con la nueva ruta raíz
            current_uucc = self.uucc_entry.text().strip()
            if not current_uucc or current_uucc.endswith("UUCC.xlsx"):
                self.uucc_entry.setText(os.path.join(abs_root, "UUCC.xlsx"))
        self._update_source_status(new_path)
        self.source_path_changed.emit(new_path)

    def _on_browse_uucc_clicked(self):
        current = self.uucc_entry.text()
        initial_dir = os.path.dirname(current) if current and os.path.exists(os.path.dirname(current)) else ""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar Archivo Maestro UUCC", initial_dir, "Archivos Excel (*.xlsx *.xls)"
        )
        if file_path:
            self.uucc_entry.setText(os.path.abspath(file_path))
            self._update_source_status()

    def _on_browse_source_clicked(self):
        current = self.source_entry.text()
        initial_dir = current if os.path.exists(current) else str(Path.home())
        dir_path = QFileDialog.getExistingDirectory(self, "Seleccionar Carpeta Raíz de Datos", initial_dir)
        if dir_path:
            abs_path = os.path.abspath(dir_path)
            self.source_entry.setText(abs_path)
            DataPaths.set_root_path(abs_path)

    def _on_browse_output_clicked(self):
        current = self.path_entry.text()
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Guardar Reporte", current, "Excel Files (*.xlsx)"
        )
        if file_path:
            self.path_entry.setText(os.path.abspath(file_path))

    def _on_hist_enable_toggled(self, checked: bool):
        self.hist_start.setEnabled(checked)
        self.hist_end.setEnabled(checked)
        if not checked:
            CURRENT_YEAR = datetime.date.today().year
            self.hist_start.setValue(BASE_YEAR)
            self.hist_end.setValue(CURRENT_YEAR)

    def _on_hist_start_changed(self, val: int):
        if self.hist_end.value() < val:
            self.hist_end.setValue(val)

    def _on_eval_mode_changed(self, index: int):
        is_range = index == 1
        self.eval_start_label.setText("Año Inicio:" if is_range else "Año:")
        self.eval_to_label.setVisible(is_range)
        self.eval_end.setVisible(is_range)

    def _on_eval_start_changed(self, val: int):
        if self.eval_mode_combo.currentIndex() == 1:
            if self.eval_end.value() < val:
                self.eval_end.setValue(val)

    def open_in_explorer(self, target_path: str):
        """Abre un archivo o carpeta en el explorador de Windows."""
        if not target_path:
            return
        abs_target = os.path.abspath(target_path)
        if not os.path.exists(abs_target):
            parent = os.path.dirname(abs_target)
            if os.path.exists(parent):
                abs_target = parent
            else:
                QMessageBox.warning(self, "Ruta no encontrada", f"La ruta especificada no existe:\n{target_path}")
                return
        try:
            os.startfile(abs_target)
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No se pudo abrir la ruta:\n{e}")

    def update_default_output_filename(self, report_type: str | list[str]):
        """Actualiza el nombre por defecto del archivo de salida según el modo elegido."""
        current_path = self.path_entry.text().strip()
        directory = os.path.dirname(current_path) if current_path else os.path.abspath("./exports")
        if isinstance(report_type, list):
            is_consolidated = len(report_type) > 1
            suffix = "_".join(report_type)
        else:
            is_consolidated = (
                report_type == CONSOLIDATED_MODE
                or set(CONSOLIDATED_REPORT_TYPES).issubset(str(report_type).replace(",", " ").split())
            )
            suffix = "INVA_INVTR_BRAFO" if is_consolidated else str(report_type)

        if is_consolidated:
            new_filename = "Reporte_Consolidado_INVA_INVTR_BRAFO.xlsx"
        else:
            new_filename = f"Reporte_Consolidado_Validaciones_{suffix}.xlsx"
        self.path_entry.setText(os.path.join(directory, new_filename))

    def get_parameters(self) -> dict:
        """Extrae el diccionario de parámetros configurados en esta pestaña."""
        is_single_year = self.eval_mode_combo.currentIndex() == 0
        eval_start_val = self.eval_start.value()
        eval_end_val = eval_start_val if is_single_year else self.eval_end.value()
        total_years_calc = (self.hist_end.value() - self.hist_start.value()) + 1

        return {
            "source_root_path": self.source_entry.text(),
            "uucc_file_path": self.uucc_entry.text(),
            "output_excel_path": self.path_entry.text(),
            "total_years": total_years_calc,
            "hist_start": self.hist_start.value(),
            "hist_end": self.hist_end.value(),
            "eval_start": eval_start_val,
            "eval_end": eval_end_val,
        }
