"""
Componentes de Interfaz de Usuario Personalizados para PyQt5.

Incluye:
- PathDropLineEdit: Campo de texto con soporte nativo de Arrastrar y Soltar (Drag & Drop)
  para archivos y carpetas, con estados visuales reactivos (hover, dragOver).
- CardFrame: Marco contenedor elevado con estética moderna para agrupar secciones lógicas.
"""

import os
from typing import List, Optional
from PyQt5.QtWidgets import QLineEdit, QFrame
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QDragEnterEvent, QDragMoveEvent, QDragLeaveEvent, QDropEvent


class PathDropLineEdit(QLineEdit):
    """
    QLineEdit con soporte interactivo para arrastrar y soltar (Drag & Drop)
    archivos y carpetas desde el explorador del sistema operativo.
    """
    pathChanged = pyqtSignal(str)

    def __init__(
        self,
        text: str = "",
        mode: str = "any",
        filter_ext: Optional[List[str]] = None,
        placeholder: str = "",
        parent=None
    ):
        """
        Args:
            text: Texto inicial de la ruta.
            mode: 'folder' (espera carpeta), 'file' (espera archivo), o 'any'.
            filter_ext: Lista opcional de extensiones permitidas (ej. ['.xlsx', '.xls']).
            placeholder: Texto guía cuando el campo está vacío.
            parent: Widget padre.
        """
        super().__init__(text, parent)
        self.mode = mode.lower()
        self.filter_ext = [ext.lower() for ext in filter_ext] if filter_ext else None
        
        self.setAcceptDrops(True)
        if placeholder:
            self.setPlaceholderText(placeholder)

        # Propiedad dinámica para el estilo CSS [dragOver="true"]
        self.setProperty("dragOver", False)

    def dragEnterEvent(self, event: QDragEnterEvent):
        """Detecta cuando un elemento es arrastrado sobre el campo."""
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls:
                local_path = urls[0].toLocalFile()
                if local_path:
                    # Validar si coincide con el modo
                    if self._is_valid_candidate(local_path):
                        self._set_drag_active(True)
                        event.acceptProposedAction()
                        return

        super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent):
        """Mantiene la acción propuesta mientras el cursor se mueve sobre el campo."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        """Restaura el aspecto visual normal al salir del campo."""
        self._set_drag_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        """Procesa y aplica la ruta soltada en el campo."""
        self._set_drag_active(False)

        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls:
                local_path = os.path.abspath(urls[0].toLocalFile())
                resolved_path = self._resolve_path_for_mode(local_path)
                
                self.setText(resolved_path)
                self.pathChanged.emit(resolved_path)
                event.acceptProposedAction()
                return

        super().dropEvent(event)

    def _is_valid_candidate(self, local_path: str) -> bool:
        """Verifica si la ruta arrastrada es compatible con la configuración del campo."""
        if not os.path.exists(local_path):
            return True  # Permitir rutas en proceso

        if self.mode == "folder":
            # Si espera carpeta, acepta carpetas o archivos (de los cuales se extraerá la carpeta contenedora)
            return True

        if self.mode == "file":
            if os.path.isdir(local_path):
                return True  # Acepta carpeta para reutilizar nombre de archivo actual
            if self.filter_ext:
                ext = os.path.splitext(local_path)[1].lower()
                return ext in self.filter_ext
            return True

        return True

    def _resolve_path_for_mode(self, raw_path: str) -> str:
        """Adapta inteligentemente la ruta según el modo (archivo vs carpeta)."""
        if self.mode == "folder":
            if os.path.isfile(raw_path):
                return os.path.dirname(raw_path)
            return raw_path

        elif self.mode == "file":
            if os.path.isdir(raw_path):
                # Si arrastran una carpeta a un campo de archivo, conservamos el nombre del archivo configurado
                current_text = self.text().strip()
                filename = os.path.basename(current_text) if current_text else "Reporte_Consolidado_Validaciones.xlsx"
                return os.path.join(raw_path, filename)
            return raw_path

        return raw_path

    def _set_drag_active(self, active: bool):
        """Actualiza la propiedad dinámica y refresca la hoja de estilos de Qt."""
        if self.property("dragOver") != active:
            self.setProperty("dragOver", active)
            self.style().unpolish(self)
            self.style().polish(self)


class CardFrame(QFrame):
    """
    Contenedor QFrame con clase CSS CardFrame para agrupar elementos visualmente
    con una estética moderna de tarjetas (fondo elevado, borde sutil y esquinas redondeadas).
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("class", "CardFrame")
        self.setFrameShape(QFrame.Shape.StyledPanel)
