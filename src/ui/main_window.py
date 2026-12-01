"""Ventana principal del asistente de auditoría CREG."""

import os
import time

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QIcon, QPixmap
from PyQt5.QtWidgets import (
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from lib.enums import CONSOLIDATED_MODE
from lib.functions import resource_path
from src.theme import get_app_stylesheet
from src.workers.pipeline_worker import PipelineWorker
from src.ui.components.header import HeaderWidget
from src.ui.components.bottom_bar import BottomBarWidget
from src.ui.components.results_dialog import ValidationResultsDialog
from src.ui.components.step_navigator import StepNavigator
from src.ui.tabs.tab_general import GeneralTabWidget
from src.ui.tabs.tab_formats import FormatsTabWidget
from src.ui.tabs.tab_rules import RulesTabWidget


class AuditApp(QMainWindow):
    """Coordina el asistente visual con el pipeline en segundo plano."""

    def __init__(
        self,
        initial_mode: str | None = None,
        initial_report_type: str | None = None,
        source_root: str | None = None,
        output_path: str | None = None,
    ):
        super().__init__()
        self.current_theme = "light"
        self.last_output_path = ""
        self.start_time = None

        self._setup_window()
        self._init_ui()
        self._connect_signals()

        if initial_mode:
            self.header.set_mode(initial_mode)
        elif initial_report_type:
            self.header.set_mode(initial_report_type)

        if source_root:
            self.tab_general.source_entry.setText(os.path.abspath(source_root))
        if output_path:
            self.tab_general.path_entry.setText(os.path.abspath(output_path))

        self._on_report_type_changed(self.header.current_report())

    def _setup_window(self):
        self.setWindowTitle("Validador CREG • Asistente de auditoría INVA / INVTR / BRAFO")
        self.resize(1180, 820)
        self.setMinimumSize(1040, 720)

        icon_path = resource_path("src/assets/ICONO AIR-E.png")
        if os.path.exists(icon_path):
            pixmap = QPixmap(icon_path).scaled(
                128, 128, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.setWindowIcon(QIcon(pixmap))

        self.setStyleSheet(get_app_stylesheet(self.current_theme))

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(18, 14, 18, 14)
        main_layout.setSpacing(12)

        self.header = HeaderWidget(self)
        main_layout.addWidget(self.header)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        self.navigator = StepNavigator([
            ("Fuentes y parámetros", "Carpetas, años y archivo de salida"),
            ("Formatos a evaluar", "Hojas 4 a 12 del reportero"),
            ("Reglas y columnas", "Validaciones activas y detalle"),
        ], self)
        splitter.addWidget(self.navigator)

        self.pages = QStackedWidget()
        self.tab_general = GeneralTabWidget(self)
        self.tab_formats = FormatsTabWidget(self)
        self.tab_rules = RulesTabWidget(self)
        self.pages.addWidget(self.tab_general)
        self.pages.addWidget(self.tab_formats)
        self.pages.addWidget(self.tab_rules)
        # Alias conservado para código/clientes que aún esperan `tabs`.
        self.tabs = self.pages
        splitter.addWidget(self.pages)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 880])
        main_layout.addWidget(splitter, 1)

        self.bottom_bar = BottomBarWidget(self)
        main_layout.addWidget(self.bottom_bar)

        self.process_timer = QTimer(self)
        self.process_timer.timeout.connect(self._update_timer_display)

    def _connect_signals(self):
        self.header.report_changed.connect(self._on_report_type_changed)
        self.header.mode_changed.connect(self._on_report_type_changed)
        self.header.theme_toggled.connect(self.toggle_theme)
        self.header.config_clicked.connect(self.on_open_column_config)

        self.navigator.step_selected.connect(self.pages.setCurrentIndex)
        self.pages.currentChanged.connect(self.navigator.set_current)

        self.bottom_bar.run_clicked.connect(self.on_run_clicked)
        self.bottom_bar.cancel_clicked.connect(self.on_cancel_clicked)
        self.bottom_bar.open_excel_clicked.connect(self.on_open_excel)
        self.bottom_bar.open_folder_clicked.connect(self.on_open_folder)

    def toggle_theme(self):
        """Alterna dinámicamente entre el tema claro y el oscuro."""
        self.current_theme = "dark" if self.current_theme == "light" else "light"
        self.setStyleSheet(get_app_stylesheet(self.current_theme))
        self.header.update_theme_button(self.current_theme == "dark")

    def _on_report_type_changed(self, _report_type: str = ""):
        """Sincroniza reglas y nombre de salida con el modo seleccionado."""
        report_types = self.header.selected_report_types()
        self.tab_rules.update_rules(report_types)
        self.tab_general.update_default_output_filename(
            report_types if len(report_types) > 1 else report_types[0]
        )

    def set_inputs_enabled(self, enabled: bool):
        """Bloquea o desbloquea los parámetros durante la ejecución."""
        self.header.mode_combo.setEnabled(enabled)
        self.header.report_combo.setEnabled(enabled and not self.header.is_consolidated())
        self.navigator.set_enabled(enabled)
        self.tab_general.setEnabled(enabled)
        self.tab_formats.setEnabled(enabled)
        self.tab_rules.setEnabled(enabled)

    def on_run_clicked(self):
        selected_formats = self.tab_formats.get_selected_formats()
        selected_validations, selected_details, val_col_names = self.tab_rules.get_rules_state()
        general_params = self.tab_general.get_parameters()
        report_types = self.header.selected_report_types()

        params = {
            "report_type": self.header.current_report(),
            "report_types": report_types,
            "selected_formats": selected_formats,
            "selected_validations": selected_validations,
            "selected_details": selected_details,
            "val_col_names": val_col_names,
            **general_params,
        }

        self.set_inputs_enabled(False)
        self.bottom_bar.set_running_state(True)
        self.bottom_bar.reset_progress_and_timer()
        self.bottom_bar.set_status("🔄 Preparando la auditoría...")

        self.worker = PipelineWorker(params)
        self.worker.progress_signal.connect(
            lambda msg, val: [
                self.bottom_bar.set_status(f"⏳ {msg}"),
                self.bottom_bar.set_progress(int(val * 100)),
            ]
        )
        self.worker.finished_signal.connect(self.on_pipeline_finished)

        self.start_time = time.time()
        self.process_timer.start(1000)
        self.worker.start()

    def on_cancel_clicked(self):
        if hasattr(self, "worker") and self.worker.isRunning():
            self.process_timer.stop()
            self.start_time = None
            self.bottom_bar.reset_progress_and_timer()
            self.bottom_bar.set_status("🛑 Deteniendo el proceso de forma segura...")
            self.bottom_bar.set_running_state(False)
            self.worker.cancel()
        else:
            self.set_inputs_enabled(True)

    def on_pipeline_finished(self, success: bool, result_message: str):
        self.process_timer.stop()
        self.set_inputs_enabled(True)
        self.bottom_bar.set_running_state(False)

        if success:
            self.last_output_path = result_message
            self.bottom_bar.enable_open_buttons(True)
            self.bottom_bar.set_status("✅ Auditoría completada con éxito.")

            try:
                results_dialog = ValidationResultsDialog(
                    report_path=result_message,
                    open_file=lambda: self.tab_general.open_in_explorer(result_message),
                    open_folder=lambda: self.tab_general.open_in_explorer(
                        os.path.dirname(result_message)
                    ),
                    parent=self,
                )
                results_dialog.exec_()
            except (OSError, ValueError, KeyError) as exc:
                QMessageBox.warning(
                    self,
                    "Reporte generado",
                    "El reporte se guardó correctamente, pero no se pudo cargar la vista "
                    f"interactiva de resultados:\n{exc}\n\nArchivo:\n{result_message}",
                )
        else:
            self.bottom_bar.reset_progress_and_timer()
            self.start_time = None
            if "cancelado" in result_message.lower():
                self.bottom_bar.set_status("🛑 Proceso cancelado por el usuario.")
            else:
                self.bottom_bar.set_status("⚠️ Proceso detenido o con observaciones.")
            QMessageBox.critical(
                self, "No se pudo completar", f"No se pudo completar el proceso:\n{result_message}"
            )

    def _update_timer_display(self):
        if self.start_time:
            elapsed_seconds = int(time.time() - self.start_time)
            minutes, seconds = divmod(elapsed_seconds, 60)
            self.bottom_bar.set_timer_text(f"⏱️ {minutes:02d}:{seconds:02d}")

    def on_open_excel(self):
        target = self.last_output_path or self.tab_general.path_entry.text()
        if target and os.path.exists(target):
            self.tab_general.open_in_explorer(target)
        else:
            QMessageBox.information(self, "Aviso", "Aún no se ha generado el archivo Excel.")

    def on_open_folder(self):
        target = self.last_output_path or self.tab_general.path_entry.text()
        folder = os.path.dirname(target) if os.path.isfile(target) else target
        self.tab_general.open_in_explorer(folder)

    def on_open_column_config(self):
        from lib.column_config import open_columns_config_in_editor, get_config_file_path

        if open_columns_config_in_editor():
            self.bottom_bar.set_status(
                "📝 columnas.json abierto. Guarde los cambios y se aplicarán en la próxima ejecución."
            )
        else:
            QMessageBox.warning(
                self,
                "Configuración de columnas",
                f"No se pudo abrir automáticamente:\n{get_config_file_path()}\n\n"
                "Puede abrirlo manualmente con cualquier editor de texto.",
            )
