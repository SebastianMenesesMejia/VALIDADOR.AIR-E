"""Launcher visual del validador CREG.

Presenta una pantalla de bienvenida clara con el modo de auditoría, la carpeta
de fuentes y la ruta de salida antes de abrir la aplicación principal.
"""

import os
import subprocess
import sys
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon, QPixmap
from PyQt5.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from lib.enums import CONSOLIDATED_MODE, CONSOLIDATED_REPORT_TYPES
from lib.functions import resource_path
from lib.paths import DataPaths
from src.theme import get_app_stylesheet
from src.widgets import PathDropLineEdit


class LauncherWindow(QWidget):
    """Asistente de inicio: elige modo, fuentes y abre la auditoría."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Validador CREG • Inicio rápido")
        self.setMinimumSize(780, 620)
        self.setStyleSheet(get_app_stylesheet("light") + self._extra_styles())

        icon_path = resource_path("src/assets/ICONO AIR-E.png")
        if os.path.exists(icon_path):
            pixmap = QPixmap(icon_path).scaled(
                96, 96, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.setWindowIcon(QIcon(pixmap))

        self._init_ui()
        self._load_defaults()
        self._update_status()

    @staticmethod
    def _extra_styles() -> str:
        return """
        QLabel.LauncherTitle {
            font-size: 24px;
            font-weight: 700;
            color: #0F172A;
        }
        QLabel.LauncherSubtitle {
            font-size: 13px;
            color: #64748B;
        }
        QFrame.LauncherCard {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
        }
        QPushButton.ModeCard {
            background-color: #F8FAFC;
            border: 1px solid #CBD5E1;
            border-radius: 10px;
            padding: 14px;
            text-align: left;
            min-height: 72px;
            font-size: 13px;
        }
        QPushButton.ModeCard[current="true"] {
            background-color: #EFF6FF;
            border: 2px solid #0055B8;
            color: #0F172A;
            font-weight: 600;
        }
        QPushButton.LaunchAction {
            background-color: #0055B8;
            color: #FFFFFF;
            border-radius: 10px;
            padding: 12px 20px;
            font-size: 15px;
            font-weight: 700;
            min-height: 44px;
        }
        QPushButton.LaunchAction:hover {
            background-color: #0B63CF;
        }
        QLabel.StatusLine {
            color: #334155;
            font-size: 12px;
            padding: 6px 0px;
        }
        """

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        header = QHBoxLayout()
        logo = QLabel()
        icon_path = resource_path("src/assets/ICONO AIR-E.png")
        if os.path.exists(icon_path):
            pixmap = QPixmap(icon_path).scaled(
                56, 56, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            logo.setPixmap(pixmap)
        header.addWidget(logo)

        titles = QVBoxLayout()
        title = QLabel("Validador CREG de Inventarios")
        title.setProperty("class", "LauncherTitle")
        subtitle = QLabel(
            "Un solo lugar para revisar INVA, INVTR y BRAFO con las reglas oficiales."
        )
        subtitle.setProperty("class", "LauncherSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch()
        layout.addLayout(header)

        mode_card = QFrame()
        mode_card.setProperty("class", "LauncherCard")
        mode_layout = QVBoxLayout(mode_card)
        mode_layout.setContentsMargins(16, 14, 16, 14)
        mode_layout.setSpacing(10)

        mode_title = QLabel("¿Qué desea auditar?")
        mode_title.setProperty("class", "SectionTitle")
        mode_layout.addWidget(mode_title)

        self.mode_group = QButtonGroup(self)
        self.consolidated_btn = QPushButton(
            "Consolidado (recomendado)\n"
            "Ejecuta INVA + INVTR + BRAFO en una sola corrida y entrega un Excel con hojas por informe."
        )
        self.consolidated_btn.setProperty("class", "ModeCard")
        self.consolidated_btn.setProperty("current", True)
        self.consolidated_btn.setCheckable(True)
        self.consolidated_btn.setChecked(True)
        self.consolidated_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.individual_btn = QPushButton(
            "Individual\n"
            "Audita únicamente el informe que seleccione (INVA, INVTR, BRAFO o BRA0)."
        )
        self.individual_btn.setProperty("class", "ModeCard")
        self.individual_btn.setProperty("current", False)
        self.individual_btn.setCheckable(True)
        self.individual_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        self.mode_group.addButton(self.consolidated_btn, 0)
        self.mode_group.addButton(self.individual_btn, 1)
        self.mode_group.idClicked.connect(self._on_mode_changed)

        mode_layout.addWidget(self.consolidated_btn)
        mode_layout.addWidget(self.individual_btn)

        individual_row = QHBoxLayout()
        individual_row.addWidget(QLabel("Informe:"))
        self.report_combo = QComboBox()
        self.report_combo.addItems(["INVA", "INVTR", "BRAFO", "BRA0"])
        self.report_combo.setEnabled(False)
        individual_row.addWidget(self.report_combo)
        individual_row.addStretch()
        mode_layout.addLayout(individual_row)
        layout.addWidget(mode_card)

        paths_card = QFrame()
        paths_card.setProperty("class", "LauncherCard")
        paths_layout = QVBoxLayout(paths_card)
        paths_layout.setContentsMargins(16, 14, 16, 14)
        paths_layout.setSpacing(10)

        paths_title = QLabel("Ubicación de los archivos")
        paths_title.setProperty("class", "SectionTitle")
        paths_layout.addWidget(paths_title)

        self.source_entry = PathDropLineEdit(
            mode="folder",
            placeholder="Arrastre aquí la carpeta que contiene 0. INVA, 0. INVTR y 0. BRAFO",
        )
        self.source_entry.textChanged.connect(self._on_source_changed)
        self.output_entry = PathDropLineEdit(
            mode="file",
            filter_ext=[".xlsx"],
            placeholder="Ruta del Excel de salida",
        )
        paths_layout.addLayout(self._path_row("Carpeta fuentes:", self.source_entry, self._browse_source))
        paths_layout.addLayout(self._path_row("Excel de salida:", self.output_entry, self._browse_output))

        self.status_label = QLabel("")
        self.status_label.setProperty("class", "StatusLine")
        self.status_label.setWordWrap(True)
        paths_layout.addWidget(self.status_label)
        layout.addWidget(paths_card)

        actions = QHBoxLayout()
        config_btn = QPushButton("⚙️ Configurar columnas")
        config_btn.setProperty("class", "SecondaryBtn")
        config_btn.clicked.connect(self._open_column_config)

        self.launch_btn = QPushButton("Abrir validador  →")
        self.launch_btn.setProperty("class", "LaunchAction")
        self.launch_btn.clicked.connect(self._launch_app)

        actions.addWidget(config_btn)
        actions.addStretch()
        actions.addWidget(self.launch_btn)
        layout.addLayout(actions)

    def _path_row(self, label: str, entry: QLineEdit, browse_callback) -> QHBoxLayout:
        row = QHBoxLayout()
        name = QLabel(label)
        name.setProperty("class", "FieldLabel")
        name.setFixedWidth(120)
        button = QPushButton("Examinar")
        button.setProperty("class", "SecondaryBtn")
        button.clicked.connect(browse_callback)
        row.addWidget(name)
        row.addWidget(entry, 1)
        row.addWidget(button)
        return row

    def _load_defaults(self):
        default_root = os.path.abspath("./")
        self.source_entry.setText(default_root)
        self.output_entry.setText(
            os.path.abspath("./exports/Reporte_Consolidado_INVA_INVTR_BRAFO.xlsx")
        )

    def _on_mode_changed(self, button_id: int):
        is_individual = button_id == 1
        self.report_combo.setEnabled(is_individual)
        for button, selected in (
            (self.consolidated_btn, not is_individual),
            (self.individual_btn, is_individual),
        ):
            button.setChecked(selected)
            button.setProperty("current", selected)
            button.style().unpolish(button)
            button.style().polish(button)

    def _on_source_changed(self, path: str):
        if path and os.path.isdir(path):
            DataPaths.set_root_path(os.path.abspath(path))
            current_output = self.output_entry.text().strip()
            if not current_output or os.path.basename(current_output).startswith("Reporte_Consolidado"):
                self.output_entry.setText(
                    os.path.join(
                        os.path.abspath(path),
                        "exports",
                        "Reporte_Consolidado_INVA_INVTR_BRAFO.xlsx",
                    )
                )
        self._update_status()

    def _update_status(self):
        root = self.source_entry.text().strip()
        if not root or not os.path.isdir(root):
            self.status_label.setText(
                "⚠️ Seleccione una carpeta raíz válida. Debe contener las carpetas "
                "0. INVA, 0. INVTR y 0. BRAFO con los libros de cada año."
            )
            return

        builders = {
            "INVA": DataPaths.get_inva_file_path,
            "INVTR": DataPaths.get_invtr_file_path,
            "BRAFO": DataPaths.get_brafo_file_path,
        }
        found, missing = [], []
        for report_type in CONSOLIDATED_REPORT_TYPES:
            try:
                path = builders[report_type](1)
                (found if os.path.isfile(path) else missing).append(report_type)
            except (OSError, ValueError):
                missing.append(report_type)

        uucc_path = os.path.join(root, "UUCC.xlsx")
        uucc_state = "✓ UUCC" if os.path.isfile(uucc_path) else "! UUCC opcional"
        status = "✓ Fuentes listas: " + ", ".join(found) if found else "⚠️ No se detectaron libros"
        if missing:
            status += " &nbsp;|&nbsp; Faltan: " + ", ".join(missing)
        status += f" &nbsp;|&nbsp; {uucc_state}"
        self.status_label.setText(status)

    def _browse_source(self):
        current = self.source_entry.text()
        initial = current if os.path.isdir(current) else str(Path.home())
        selected = QFileDialog.getExistingDirectory(self, "Carpeta de fuentes CREG", initial)
        if selected:
            self.source_entry.setText(os.path.abspath(selected))

    def _browse_output(self):
        current = self.output_entry.text()
        selected, _ = QFileDialog.getSaveFileName(
            self, "Guardar reporte", current, "Archivos Excel (*.xlsx)"
        )
        if selected:
            self.output_entry.setText(os.path.abspath(selected))

    def _open_column_config(self):
        from lib.column_config import open_columns_config_in_editor

        if not open_columns_config_in_editor():
            QMessageBox.warning(
                self, "Configuración", "No se pudo abrir el archivo config/columnas.json."
            )

    def _launch_app(self):
        command = [sys.executable, "main.py"]
        if self.individual_btn.isChecked():
            command += ["--mode", "individual", "--report-type", self.report_combo.currentText()]
        else:
            command += ["--mode", CONSOLIDATED_MODE]
        source = self.source_entry.text().strip()
        output = self.output_entry.text().strip()
        if source:
            command += ["--source-root", source]
        if output:
            command += ["--output", output]

        try:
            subprocess.Popen(command, cwd=os.path.dirname(os.path.abspath(__file__)))
            self.close()
        except OSError as exc:
            QMessageBox.critical(
                self, "No se pudo iniciar", f"Error al abrir el validador:\n{exc}"
            )


def main():
    from PyQt5.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = LauncherWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
