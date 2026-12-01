"""
Componente de Barra de Acciones Inferior: Estado, cronómetro, progreso y botones de acción.
"""

from PyQt5.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton
)
from PyQt5.QtCore import Qt, pyqtSignal

from src.widgets import CardFrame


class BottomBarWidget(CardFrame):
    """
    Panel inferior con indicadores de estado, cronómetro reactivo,
    barra de progreso estilizada y botones de inicio, cancelación y apertura de reporte.
    """
    run_clicked = pyqtSignal()
    cancel_clicked = pyqtSignal()
    open_excel_clicked = pyqtSignal()
    open_folder_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        bottom_layout = QVBoxLayout(self)
        bottom_layout.setContentsMargins(12, 10, 12, 10)
        bottom_layout.setSpacing(8)

        # ---------------------------------------------------------------------
        # Fila de Estado y Cronómetro
        # ---------------------------------------------------------------------
        status_row = QHBoxLayout()
        self.status_label = QLabel("🟢 Listo para auditar INVA, INVTR y BRAFO en una sola ejecución.")
        self.status_label.setProperty("class", "FieldLabel")

        self.timer_label = QLabel("⏱️ 00:00")
        self.timer_label.setObjectName("timerBadge")

        status_row.addWidget(self.status_label)
        status_row.addStretch()
        status_row.addWidget(self.timer_label)
        bottom_layout.addLayout(status_row)

        # ---------------------------------------------------------------------
        # Barra de Progreso con Gradiente
        # ---------------------------------------------------------------------
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")
        bottom_layout.addWidget(self.progress_bar)

        # ---------------------------------------------------------------------
        # Botones de Acción
        # ---------------------------------------------------------------------
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(12)

        self.run_button = QPushButton("▶ Ejecutar auditoría")
        self.run_button.setProperty("class", "PrimaryAction")
        self.run_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_button.clicked.connect(self.run_clicked.emit)

        self.cancel_button = QPushButton("Cancelar")
        self.cancel_button.setObjectName("cancelButton")
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_clicked.emit)

        self.open_excel_btn = QPushButton("Abrir Excel")
        self.open_excel_btn.setProperty("class", "SecondaryBtn")
        self.open_excel_btn.setMinimumHeight(40)
        self.open_excel_btn.setEnabled(False)
        self.open_excel_btn.setToolTip("Abre el archivo Excel recién generado")
        self.open_excel_btn.clicked.connect(self.open_excel_clicked.emit)

        self.open_folder_btn = QPushButton("Abrir Carpeta")
        self.open_folder_btn.setProperty("class", "SecondaryBtn")
        self.open_folder_btn.setMinimumHeight(40)
        self.open_folder_btn.setEnabled(False)
        self.open_folder_btn.setToolTip("Abre la carpeta que contiene el reporte exportado")
        self.open_folder_btn.clicked.connect(self.open_folder_clicked.emit)

        buttons_layout.addWidget(self.run_button, 3)
        buttons_layout.addWidget(self.cancel_button, 1)
        buttons_layout.addWidget(self.open_excel_btn, 1)
        buttons_layout.addWidget(self.open_folder_btn, 1)
        bottom_layout.addLayout(buttons_layout)

    def set_running_state(self, running: bool):
        """Ajusta la disponibilidad de los botones según el estado de ejecución."""
        self.run_button.setEnabled(not running)
        self.cancel_button.setEnabled(running)

    def set_status(self, text: str):
        self.status_label.setText(text)

    def set_progress(self, percent: int):
        self.progress_bar.setValue(percent)

    def set_timer_text(self, text: str):
        self.timer_label.setText(text)

    def reset_progress_and_timer(self):
        self.progress_bar.setValue(0)
        self.timer_label.setText("⏱️ 00:00")

    def enable_open_buttons(self, enabled: bool = True):
        self.open_excel_btn.setEnabled(enabled)
        self.open_folder_btn.setEnabled(enabled)
