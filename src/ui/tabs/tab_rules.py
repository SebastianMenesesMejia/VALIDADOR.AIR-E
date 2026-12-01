"""
Pestaña 3: Reglas y Encabezados Dinámicos.
Permite activar/desactivar reglas de validación y configurar columnas detalladas por reporte CREG.
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox,
    QLineEdit, QScrollArea, QFrame
)

from lib.enums import CONSOLIDATED_MODE, CONSOLIDATED_REPORT_TYPES
from src.config_validations import VALIDATIONS_REGISTRY
from src.widgets import CardFrame


class RulesTabWidget(QWidget):
    """
    Componente que renderiza dinámicamente el catálogo de reglas de validación
    y sus columnas detalladas según el tipo de reporte seleccionado (BRA0, INVA, BRAFO).
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.dynamic_rules_ui = {}
        self._init_ui()

    def _init_ui(self):
        tab_layout = QVBoxLayout(self)
        tab_layout.setContentsMargins(14, 14, 14, 14)
        tab_layout.setSpacing(10)

        # ---------------------------------------------------------------------
        # Tarjeta de Controles Maestros y Buscador
        # ---------------------------------------------------------------------
        master_rules_card = CardFrame()
        master_rules_layout = QVBoxLayout(master_rules_card)
        master_rules_layout.setContentsMargins(12, 10, 12, 10)
        master_rules_layout.setSpacing(8)

        # Fila Superior: Checkboxes Maestros y Contador
        top_controls_layout = QHBoxLayout()
        top_controls_layout.setSpacing(16)

        self.master_cb_rules = QCheckBox("Activar Todas las Reglas")
        self.master_cb_rules.setProperty("class", "FieldLabel")
        self.master_cb_rules.setChecked(True)
        self.master_cb_rules.toggled.connect(self._toggle_all_rules)

        self.master_cb_details = QCheckBox("Detallar Todas las Columnas")
        self.master_cb_details.setProperty("class", "FieldLabel")
        self.master_cb_details.setChecked(False)
        self.master_cb_details.toggled.connect(self._toggle_all_details)

        self.rules_counter_label = QLabel("")
        self.rules_counter_label.setProperty("class", "MutedHint")

        self.scope_label = QLabel("")
        self.scope_label.setProperty("class", "StatusOk")

        top_controls_layout.addWidget(self.master_cb_rules)
        top_controls_layout.addWidget(self.master_cb_details)
        top_controls_layout.addWidget(self.rules_counter_label)
        top_controls_layout.addStretch()
        top_controls_layout.addWidget(self.scope_label)
        master_rules_layout.addLayout(top_controls_layout)

        # Buscador Interactivo en Tiempo Real
        self.rule_search_entry = QLineEdit()
        self.rule_search_entry.setPlaceholderText("🔍 Filtrar reglas por nombre o columna en tiempo real...")
        self.rule_search_entry.setClearButtonEnabled(True)
        self.rule_search_entry.textChanged.connect(self._on_filter_rules)
        master_rules_layout.addWidget(self.rule_search_entry)

        tab_layout.addWidget(master_rules_card)

        # ---------------------------------------------------------------------
        # Área de Desplazamiento (Scroll Area) para Reglas Dinámicas
        # ---------------------------------------------------------------------
        self.rules_scroll = QScrollArea()
        self.rules_scroll.setWidgetResizable(True)
        self.rules_scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.rules_container = QWidget()
        self.rules_container_layout = QVBoxLayout(self.rules_container)
        self.rules_container_layout.setContentsMargins(2, 2, 2, 2)
        self.rules_container_layout.setSpacing(6)

        self.rules_scroll.setWidget(self.rules_container)
        tab_layout.addWidget(self.rules_scroll)

    def update_rules(self, report_types: str | list[str]):
        """Renderiza la unión de reglas de uno o varios informes."""
        self._clear_layout(self.rules_container_layout)
        self.dynamic_rules_ui.clear()

        if isinstance(report_types, str):
            normalized = report_types.strip().upper()
            if normalized in {CONSOLIDATED_MODE, "CONSOLIDADO", "CONSOLIDATED", "TODOS"}:
                scopes = list(CONSOLIDATED_REPORT_TYPES)
            else:
                scopes = [report_types]
        else:
            scopes = list(report_types)

        merged: dict[str, tuple[object, list[str]]] = {}
        for report_type in scopes:
            for rule_key, config in VALIDATIONS_REGISTRY.get(report_type, {}).items():
                if rule_key in merged:
                    merged[rule_key][1].append(report_type)
                else:
                    merged[rule_key] = (config, [report_type])

        self.scope_label.setText("Aplica a: " + ", ".join(scopes))

        if not merged:
            no_rules_label = QLabel("⚠️ No hay reglas configuradas para estos informes.")
            no_rules_label.setProperty("class", "EmptyNotice")
            self.rules_container_layout.addWidget(no_rules_label)
            self.rules_counter_label.setText("(0 reglas disponibles)")
            return

        for rule_key, (config, report_scope) in merged.items():
            row_frame = QFrame()
            row_frame.setProperty("class", "RuleRowFrame")
            row = QHBoxLayout(row_frame)
            row.setContentsMargins(6, 4, 6, 4)
            row.setSpacing(10)

            cb_rule = QCheckBox(config.label)
            cb_rule.setChecked(self.master_cb_rules.isChecked())
            cb_rule.setToolTip("Aplica a: " + ", ".join(report_scope))
            cb_rule.setMinimumWidth(260)

            cb_detail = QCheckBox("Columna:")
            cb_detail.setChecked(self.master_cb_details.isChecked())
            cb_detail.setFixedWidth(80)

            entry = QLineEdit(config.default_col)
            entry.setEnabled(cb_detail.isChecked())
            cb_detail.toggled.connect(entry.setEnabled)

            row.addWidget(cb_rule)
            row.addWidget(cb_detail)
            row.addWidget(entry, 1)

            self.rules_container_layout.addWidget(row_frame)

            self.dynamic_rules_ui[rule_key] = {
                "frame": row_frame,
                "checkbox": cb_rule,
                "detail_checkbox": cb_detail,
                "entry": entry,
            }

        self.rules_container_layout.addStretch()
        self._on_filter_rules(self.rule_search_entry.text())

    def _on_filter_rules(self, text: str = ""):
        query = (text or "").strip().lower()
        visible_count = 0
        total_count = len(self.dynamic_rules_ui)
        for widgets in self.dynamic_rules_ui.values():
            label_text = widgets["checkbox"].text().lower()
            col_text = widgets["entry"].text().lower()
            matches = (query in label_text or query in col_text) if query else True
            widgets["frame"].setVisible(matches)
            if matches:
                visible_count += 1

        if total_count > 0:
            if query:
                self.rules_counter_label.setText(f"({visible_count} de {total_count} reglas visibles)")
            else:
                self.rules_counter_label.setText(f"({total_count} reglas disponibles)")
        else:
            self.rules_counter_label.setText("(0 reglas disponibles)")

    def _toggle_all_rules(self, checked: bool):
        query = self.rule_search_entry.text().strip()
        for widgets in self.dynamic_rules_ui.values():
            if not query or widgets["frame"].isVisible():
                widgets["checkbox"].setChecked(checked)

    def _toggle_all_details(self, checked: bool):
        query = self.rule_search_entry.text().strip()
        for widgets in self.dynamic_rules_ui.values():
            if not query or widgets["frame"].isVisible():
                widgets["detail_checkbox"].setChecked(checked)

    def _clear_layout(self, layout):
        if layout is not None:
            while layout.count():
                item = layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
                else:
                    self._clear_layout(item.layout())

    def get_rules_state(self) -> tuple[dict, dict, dict]:
        """
        Retorna:
        - selected_validations: dict[rule_key, bool]
        - selected_details: dict[rule_key, bool]
        - val_col_names: dict[rule_key, str]
        """
        selected_validations = {}
        selected_details = {}
        val_col_names = {}

        for rule_key, widgets in self.dynamic_rules_ui.items():
            selected_validations[rule_key] = widgets["checkbox"].isChecked()
            selected_details[rule_key] = widgets["detail_checkbox"].isChecked()
            val_col_names[rule_key] = widgets["entry"].text().strip()

        return selected_validations, selected_details, val_col_names
