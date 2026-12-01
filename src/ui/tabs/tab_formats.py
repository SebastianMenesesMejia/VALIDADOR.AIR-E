"""
Pestaña 2: Formatos a Evaluar.
Permite seleccionar los formatos CREG a auditar con filtro de búsqueda en tiempo real y selector maestro.
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox,
    QLineEdit, QListWidget, QListWidgetItem
)
from PyQt5.QtCore import Qt

from lib.enums import Formats
from src.widgets import CardFrame


class FormatsTabWidget(QWidget):
    """
    Componente para la selección dinámica y filtrado en tiempo real de formatos regulatorios CREG.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.dynamic_formats_ui = {}
        self._init_ui()

    def _init_ui(self):
        tab_layout = QVBoxLayout(self)
        tab_layout.setContentsMargins(14, 14, 14, 14)
        tab_layout.setSpacing(10)

        fmt_card = CardFrame()
        fmt_card_layout = QVBoxLayout(fmt_card)
        fmt_card_layout.setContentsMargins(12, 10, 12, 10)
        fmt_card_layout.setSpacing(8)

        # ---------------------------------------------------------------------
        # Fila Superior: Selector Maestro y Contador
        # ---------------------------------------------------------------------
        fmt_top_layout = QHBoxLayout()
        self.master_cb_formats = QCheckBox("Seleccionar Todos los Formatos")
        self.master_cb_formats.setProperty("class", "FieldLabel")
        self.master_cb_formats.setChecked(True)
        self.master_cb_formats.toggled.connect(self._toggle_all_formats)

        self.formats_counter_label = QLabel(f"({len(Formats)} formatos disponibles)")
        self.formats_counter_label.setProperty("class", "MutedHint")

        fmt_top_layout.addWidget(self.master_cb_formats)
        fmt_top_layout.addWidget(self.formats_counter_label)
        fmt_top_layout.addStretch()
        fmt_card_layout.addLayout(fmt_top_layout)

        hint = QLabel(
            "INVTR y BRAFO reportan formatos 4 a 12; los formatos N1 (11 y 12) "
            "usan reglas de codificación diferentes."
        )
        hint.setProperty("class", "MutedHint")
        hint.setWordWrap(True)
        fmt_card_layout.addWidget(hint)

        # ---------------------------------------------------------------------
        # Buscador Interactivo en Tiempo Real
        # ---------------------------------------------------------------------
        self.format_search_entry = QLineEdit()
        self.format_search_entry.setPlaceholderText("🔍 Filtrar formatos por nombre en tiempo real...")
        self.format_search_entry.setClearButtonEnabled(True)
        self.format_search_entry.textChanged.connect(self._on_filter_formats)
        fmt_card_layout.addWidget(self.format_search_entry)

        # ---------------------------------------------------------------------
        # Lista de Formatos con Checkboxes
        # ---------------------------------------------------------------------
        self.formats_list = QListWidget()

        for fmt in Formats:
            item = QListWidgetItem(fmt.name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            item.setData(Qt.ItemDataRole.UserRole, fmt)
            self.formats_list.addItem(item)
            self.dynamic_formats_ui[fmt.name] = {"checkbox": item}

        fmt_card_layout.addWidget(self.formats_list)
        tab_layout.addWidget(fmt_card)

    def _on_filter_formats(self, text: str):
        query = text.strip().lower()
        visible_count = 0
        for i in range(self.formats_list.count()):
            item = self.formats_list.item(i)
            matches = (query in item.text().lower()) if query else True
            item.setHidden(not matches)
            if matches:
                visible_count += 1
        self.formats_counter_label.setText(f"({visible_count} de {len(Formats)} formatos visibles)")

    def _toggle_all_formats(self, checked: bool):
        for widgets in self.dynamic_formats_ui.values():
            widgets["checkbox"].setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)

    def get_selected_formats(self) -> list:
        """Devuelve la lista de formatos (enum Formats) actualmente seleccionados."""
        return [
            self.formats_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.formats_list.count())
            if self.formats_list.item(i).checkState() == Qt.CheckState.Checked
        ]
