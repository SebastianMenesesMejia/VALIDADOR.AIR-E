"""Navegador lateral de pasos para la interfaz en forma de asistente."""

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import QButtonGroup, QFrame, QPushButton, QVBoxLayout


class StepNavigator(QFrame):
    """Lista de pasos clicables que navegan las páginas de la auditoría."""

    step_selected = pyqtSignal(int)

    def __init__(self, steps: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self.setProperty("class", "StepNavigator")
        self._buttons: list[QPushButton] = []
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._init_ui(steps)

    def _init_ui(self, steps: list[tuple[str, str]]):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 10, 8, 10)
        layout.setSpacing(8)

        for index, (title, description) in enumerate(steps):
            button = QPushButton(f"{index + 1}. {title}\n{description}")
            button.setProperty("class", "StepCard")
            button.setProperty("current", index == 0)
            button.setCheckable(True)
            button.setChecked(index == 0)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked, step=index: self.step_selected.emit(step))
            self._group.addButton(button, index)
            self._buttons.append(button)
            layout.addWidget(button)

        layout.addStretch()

    def set_current(self, index: int):
        for step, button in enumerate(self._buttons):
            is_current = step == index
            button.setProperty("current", is_current)
            button.setChecked(is_current)
            button.style().unpolish(button)
            button.style().polish(button)

    def set_enabled(self, enabled: bool):
        for button in self._buttons:
            button.setEnabled(enabled)
