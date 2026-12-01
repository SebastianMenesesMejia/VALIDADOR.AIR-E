from collections.abc import Callable

import pandas as pd
from PyQt5.QtCore import QSortFilterProxyModel, Qt
from PyQt5.QtGui import QStandardItem, QStandardItemModel
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
)


class _ResultsFilterProxyModel(QSortFilterProxyModel):
    def __init__(self, source_model: QStandardItemModel, parent=None):
        super().__init__(parent)
        self.setSourceModel(source_model)
        self._query = ""
        self._format_filter = ""
        self._report_filter = ""
        self._format_column = next(
            (
                column
                for column in range(source_model.columnCount())
                if source_model.headerData(column, Qt.Orientation.Horizontal)
                in {"Formato", "Hoja"}
            ),
            -1,
        )
        self._report_column = next(
            (
                column
                for column in range(source_model.columnCount())
                if source_model.headerData(column, Qt.Orientation.Horizontal) == "Informe"
            ),
            -1,
        )

    def set_query(self, query: str):
        self._query = query.strip().casefold()
        self.invalidateFilter()

    def set_format_filter(self, format_name: str):
        self._format_filter = "" if format_name == "Todos" else format_name
        self.invalidateFilter()

    def set_report_filter(self, report_name: str):
        self._report_filter = "" if report_name == "Todos" else report_name
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row: int, source_parent) -> bool:
        model = self.sourceModel()
        if self._format_filter and self._format_column >= 0:
            index = model.index(source_row, self._format_column, source_parent)
            if str(model.data(index) or "") != self._format_filter:
                return False
        if self._report_filter and self._report_column >= 0:
            index = model.index(source_row, self._report_column, source_parent)
            if str(model.data(index) or "") != self._report_filter:
                return False

        if not self._query:
            return True

        return any(
            self._query in str(model.data(model.index(source_row, column, source_parent)) or "").casefold()
            for column in range(model.columnCount())
        )


class _FindingsTab(QWidget):
    def __init__(self, title: str, dataframe: pd.DataFrame, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar por archivo, formato, campo, valor o mensaje...")
        self.format_filter = QComboBox()
        self.format_filter.addItem("Todos")
        if "Formato" in dataframe.columns:
            self.format_filter.addItems(
                sorted(str(value) for value in dataframe["Formato"].dropna().unique())
            )

        self.report_filter = QComboBox()
        self.report_filter.addItem("Todos")
        if "Informe" in dataframe.columns:
            self.report_filter.addItems(
                sorted(str(value) for value in dataframe["Informe"].dropna().unique())
            )

        controls.addWidget(QLabel("Buscar:"))
        controls.addWidget(self.search_input, 1)
        controls.addWidget(QLabel("Informe:"))
        controls.addWidget(self.report_filter)
        controls.addWidget(QLabel("Formato:"))
        controls.addWidget(self.format_filter)
        layout.addLayout(controls)

        self.table = QTableView()
        self.source_model = QStandardItemModel(self)
        self.source_model.setHorizontalHeaderLabels([str(column) for column in dataframe.columns])
        for row in dataframe.itertuples(index=False, name=None):
            items = [
                QStandardItem("" if pd.isna(value) else str(value))
                for value in row
            ]
            for item in items:
                item.setEditable(False)
            self.source_model.appendRow(items)

        self.proxy_model = _ResultsFilterProxyModel(self.source_model, self)
        self.table.setModel(self.proxy_model)
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.resizeColumnsToContents()
        layout.addWidget(self.table, 1)

        self.search_input.textChanged.connect(self.proxy_model.set_query)
        self.format_filter.currentTextChanged.connect(self.proxy_model.set_format_filter)
        self.report_filter.currentTextChanged.connect(self.proxy_model.set_report_filter)


class ValidationResultsDialog(QDialog):
    def __init__(
        self,
        report_path: str,
        open_file: Callable[[], None],
        open_folder: Callable[[], None],
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Resultados de la auditoría")
        self.resize(1100, 720)
        self.setMinimumSize(850, 550)

        summary = pd.read_excel(report_path, sheet_name="Resumen")
        errors = pd.read_excel(report_path, sheet_name="Errores")
        warnings = pd.read_excel(report_path, sheet_name="Advertencias")
        summary_values = dict(zip(summary["Indicador"], summary["Resultado"]))

        layout = QVBoxLayout(self)
        metrics = QHBoxLayout()
        for label in (
            "Informes evaluados",
            "Registros analizados",
            "Total de errores",
            "Total de advertencias",
            "Porcentaje de cumplimiento",
        ):
            value = summary_values.get(label, "N/D")
            metric = QLabel(f"<b>{label}</b><br>{value}")
            metric.setProperty("class", "MetricCard")
            metric.setAlignment(Qt.AlignmentFlag.AlignCenter)
            metric.setWordWrap(True)
            metrics.addWidget(metric, 1)
        layout.addLayout(metrics)

        self.tabs = QTabWidget()
        self.tabs.addTab(_FindingsTab("Errores", errors, self), f"Errores ({len(errors)})")
        self.tabs.addTab(
            _FindingsTab("Advertencias", warnings, self),
            f"Advertencias ({len(warnings)})",
        )
        layout.addWidget(self.tabs, 1)

        actions = QHBoxLayout()
        actions.addStretch()
        open_excel_button = QPushButton("Abrir Excel")
        open_folder_button = QPushButton("Abrir carpeta")
        close_button = QPushButton("Cerrar")
        actions.addWidget(open_excel_button)
        actions.addWidget(open_folder_button)
        actions.addWidget(close_button)
        layout.addLayout(actions)

        open_excel_button.clicked.connect(open_file)
        open_folder_button.clicked.connect(open_folder)
        close_button.clicked.connect(self.accept)
