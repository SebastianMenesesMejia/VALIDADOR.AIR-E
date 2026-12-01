"""Cabecera del asistente: branding, modo de auditoría y selector de informe."""

import os

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from lib.enums import CONSOLIDATED_MODE, CONSOLIDATED_REPORT_TYPES
from lib.functions import resource_path


class HeaderWidget(QFrame):
    """Cabecera clara por tarjetas con selección de modo e informes."""

    report_changed = pyqtSignal(str)
    mode_changed = pyqtSignal(str)
    theme_toggled = pyqtSignal()
    config_clicked = pyqtSignal()

    INDIVIDUAL_MODE = "Auditoría individual"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("class", "HeaderCard")
        self._chips: dict[str, QLabel] = {}
        self._init_ui()
        self._sync_visibility()

    def _init_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(16, 12, 16, 12)
        outer_layout.setSpacing(10)

        top_layout = QHBoxLayout()
        top_layout.setSpacing(12)

        logo_label = QLabel()
        icon_path = resource_path("src/assets/ICONO AIR-E.png")
        if os.path.exists(icon_path):
            pixmap = QPixmap(icon_path).scaled(
                40, 40, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            logo_label.setPixmap(pixmap)
        top_layout.addWidget(logo_label)

        title_container = QVBoxLayout()
        title_container.setSpacing(2)

        title = QLabel("Validador CREG de Inventarios")
        title.setProperty("class", "HeaderTitle")
        subtitle = QLabel(
            "Asistente de auditoría para INVA, INVTR y BRAFO - Air-e"
        )
        subtitle.setProperty("class", "HeaderSubtitle")
        title_container.addWidget(title)
        title_container.addWidget(subtitle)
        top_layout.addLayout(title_container)
        top_layout.addStretch()

        self.config_btn = QPushButton("Columnas (JSON)")
        self.config_btn.setProperty("class", "SecondaryBtn")
        self.config_btn.setToolTip("Editar nombres y alias de columnas sin recompilar")
        self.config_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.config_btn.clicked.connect(self.config_clicked.emit)
        top_layout.addWidget(self.config_btn)

        self.theme_btn = QPushButton("Modo oscuro")
        self.theme_btn.setProperty("class", "SecondaryBtn")
        self.theme_btn.setToolTip("Alternar entre tema claro y oscuro")
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.theme_toggled.emit)
        top_layout.addWidget(self.theme_btn)

        outer_layout.addLayout(top_layout)

        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(12)

        mode_label = QLabel("1. Modo de auditoría")
        mode_label.setProperty("class", "FieldLabel")

        self.mode_combo = QComboBox()
        self.mode_combo.addItems([
            f"Consolidado (INVA + INVTR + BRAFO)",
            self.INDIVIDUAL_MODE,
        ])
        self.mode_combo.setToolTip(
            "El modo consolidado ejecuta los tres informes en una sola corrida "
            "y genera un único Excel con hojas por informe."
        )
        self.mode_combo.currentTextChanged.connect(self._on_mode_changed)
        controls_layout.addWidget(mode_label)
        controls_layout.addWidget(self.mode_combo, 2)

        report_label = QLabel("Informe")
        report_label.setProperty("class", "FieldLabel")
        self.report_label = report_label

        self.report_combo = QComboBox()
        self.report_combo.addItems(["INVA", "INVTR", "BRAFO", "BRA0"])
        self.report_combo.setToolTip(
            "Seleccione un informe cuando el modo individual esté activo."
        )
        self.report_combo.currentTextChanged.connect(self.report_changed.emit)
        controls_layout.addWidget(report_label)
        controls_layout.addWidget(self.report_combo, 1)

        chips_layout = QHBoxLayout()
        chips_layout.setSpacing(6)
        for report_type in CONSOLIDATED_REPORT_TYPES:
            chip = QLabel(report_type)
            chip.setProperty("class", "ReportChip")
            chip.setProperty("active", True)
            chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._chips[report_type] = chip
            chips_layout.addWidget(chip)
        self.chips_container = chips_layout
        controls_layout.addLayout(chips_layout)
        controls_layout.addStretch()

        outer_layout.addLayout(controls_layout)

    def _on_mode_changed(self, _text: str):
        self._sync_visibility()
        self._sync_chips()
        self.mode_changed.emit(self.current_report())

    def _sync_visibility(self):
        is_individual = self.mode_combo.currentText() == self.INDIVIDUAL_MODE
        self.report_combo.setVisible(is_individual)
        self.report_label.setVisible(is_individual)

    def _sync_chips(self):
        active = set(self.selected_report_types())
        for report_type, chip in self._chips.items():
            chip.setProperty("active", report_type in active)
            chip.style().unpolish(chip)
            chip.style().polish(chip)

    def current_report(self) -> str:
        """Compatibilidad con el resto de la aplicación: modo o informe activo."""
        if self.mode_combo.currentText() == self.INDIVIDUAL_MODE:
            return self.report_combo.currentText()
        return CONSOLIDATED_MODE

    def selected_report_types(self) -> list[str]:
        if self.mode_combo.currentText() == self.INDIVIDUAL_MODE:
            return [self.report_combo.currentText()]
        return list(CONSOLIDATED_REPORT_TYPES)

    def is_consolidated(self) -> bool:
        return self.mode_combo.currentText() != self.INDIVIDUAL_MODE

    def set_mode(self, mode: str):
        normalized = (mode or "").strip().upper()
        if normalized in {CONSOLIDATED_MODE, "CONSOLIDADO", "CONSOLIDATED", "TODOS"}:
            self.mode_combo.setCurrentIndex(0)
        elif normalized in {"INDIVIDUAL", "INVA", "INVTR", "INVRT", "BRAFO", "BRA0"}:
            self.mode_combo.setCurrentIndex(1)
            if normalized != "INDIVIDUAL":
                self.report_combo.setCurrentText(
                    "INVTR" if normalized == "INVRT" else normalized
                )
        self._sync_visibility()
        self._sync_chips()

    def update_theme_button(self, is_dark: bool):
        """Muestra la acción disponible, no el estado actual del tema."""
        self.theme_btn.setText("Modo claro" if is_dark else "Modo oscuro")
