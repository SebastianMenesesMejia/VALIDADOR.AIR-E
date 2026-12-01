"""
Sistema de Temas y Compilador de Variables CSS para PyQt5.

Este módulo permite utilizar sintaxis nativa de Variables CSS (:root { --var: valor; } y var(--var))
dentro de las hojas de estilo de Qt (QSS), preprocesándolas y compilar una hoja de estilos
100% compatible con el motor de Qt.
"""

import re
from typing import Dict, Optional

# =============================================================================
# DICCIONARIOS DE VARIABLES CSS (TEMA OSCURO Y TEMA CLARO)
# =============================================================================
DARK_THEME_VARIABLES = {
    # Superficies y Fondos
    "--bg-app": "#0D1117",
    "--bg-surface": "#161B24",
    "--bg-surface-elevated": "#1C2230",
    "--bg-card": "#181D28",
    "--bg-card-header": "#1E2433",
    "--bg-input": "#10141D",
    "--bg-input-hover": "#171C28",
    "--bg-input-focus": "#161D2D",
    "--bg-hover": "#222A3A",
    "--bg-selected": "#28344D",
    "--bg-drag-over": "#132438",

    # Colores de Marca y Acento (Air-e blue + Teal CREG)
    "--brand-primary": "#0055B8",
    "--brand-primary-hover": "#0E6BE0",
    "--brand-primary-active": "#00408A",
    "--brand-primary-dim": "rgba(0, 85, 184, 0.20)",

    "--accent-teal": "#00BFA5",
    "--accent-teal-hover": "#00E0C2",
    "--accent-teal-active": "#009E88",
    "--accent-teal-dim": "rgba(0, 191, 165, 0.15)",
    "--accent-cyan": "#0EA5E9",
    "--accent-cyan-glow": "#38BDF8",

    # Estados
    "--danger": "#DC2626",
    "--danger-hover": "#EF4444",
    "--danger-active": "#B91C1C",
    "--warning": "#F59E0B",
    "--success": "#10B981",

    # Bordes y Divisores
    "--border-subtle": "#212738",
    "--border-default": "#2D354B",
    "--border-highlight": "#3E4A68",
    "--border-focus": "#00BFA5",
    "--border-drag": "#38BDF8",

    # Tipografía
    "--text-primary": "#F8FAFC",
    "--text-secondary": "#CBD5E1",
    "--text-muted": "#8593A8",
    "--text-dim": "#576479",
    "--font-family": "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Inter', 'Roboto', 'Helvetica Neue', sans-serif",
    "--font-size-xs": "11px",
    "--font-size-sm": "12px",
    "--font-size-base": "13px",
    "--font-size-md": "14px",
    "--font-size-lg": "16px",
    "--font-size-title": "18px",

    # Radios y Dimensiones
    "--radius-sm": "4px",
    "--radius-md": "8px",
    "--radius-lg": "12px",
    "--radius-pill": "9999px",
}

LIGHT_THEME_VARIABLES = {
    # Superficies y Fondos
    "--bg-app": "#F2F2F2",
    "--bg-surface": "#FFFFFF",
    "--bg-surface-elevated": "#F8FAFC",
    "--bg-card": "#FFFFFF",
    "--bg-card-header": "#F8FAFC",
    "--bg-input": "#FFFFFF",
    "--bg-input-hover": "#F8FAFC",
    "--bg-input-focus": "#FFFFFF",
    "--bg-hover": "#E2E8F0",
    "--bg-selected": "#E0E7FF",
    "--bg-drag-over": "#E0F2FE",

    # Colores de Marca y Acento (Air-e blue + Teal CREG)
    "--brand-primary": "#0055B8",
    "--brand-primary-hover": "#0B63CF",
    "--brand-primary-active": "#00408A",
    "--brand-primary-dim": "rgba(0, 85, 184, 0.12)",

    "--accent-teal": "#0D9488",
    "--accent-teal-hover": "#0F766E",
    "--accent-teal-active": "#115E59",
    "--accent-teal-dim": "rgba(13, 148, 136, 0.15)",
    "--accent-cyan": "#0284C7",
    "--accent-cyan-glow": "#0284C7",

    # Estados
    "--danger": "#DC2626",
    "--danger-hover": "#EF4444",
    "--danger-active": "#B91C1C",
    "--warning": "#D97706",
    "--success": "#16A34A",

    # Bordes y Divisores
    "--border-subtle": "#E2E8F0",
    "--border-default": "#CBD5E1",
    "--border-highlight": "#94A3B8",
    "--border-focus": "#0055B8",
    "--border-drag": "#0284C7",

    # Tipografía
    "--text-primary": "#0F172A",
    "--text-secondary": "#334155",
    "--text-muted": "#64748B",
    "--text-dim": "#94A3B8",
    "--font-family": "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Inter', 'Roboto', 'Helvetica Neue', sans-serif",
    "--font-size-xs": "11px",
    "--font-size-sm": "12px",
    "--font-size-base": "13px",
    "--font-size-md": "14px",
    "--font-size-lg": "16px",
    "--font-size-title": "18px",

    # Radios y Dimensiones
    "--radius-sm": "4px",
    "--radius-md": "8px",
    "--radius-lg": "12px",
    "--radius-pill": "9999px",
}

CSS_VARIABLES = DARK_THEME_VARIABLES

# =============================================================================
# HOJA DE ESTILOS BASE CON VARIABLES CSS
# =============================================================================
DEFAULT_THEME_CSS = """
:root {
    /* Las variables se inyectan dinámicamente desde CSS_VARIABLES */
}

/* =========================================================================
 * REGLAS GLOBALES Y VENTANA
 * ========================================================================= */
* {
    font-family: var(--font-family);
    font-size: var(--font-size-base);
    color: var(--text-primary);
}

QMainWindow {
    background-color: var(--bg-app);
}

QWidget {
    background-color: var(--bg-app);
}

QLabel {
    color: var(--text-primary);
    background-color: transparent;
    font-size: var(--font-size-base);
}

/* =========================================================================
 * TARJETAS Y CONTENEDORES AGRUPADOS
 * ========================================================================= */
QFrame.CardFrame {
    background-color: var(--bg-card);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-md);
    padding: 12px;
}

QFrame.HeaderCard {
    background-color: var(--bg-surface);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-md);
    padding: 10px 15px;
}

QFrame.RuleRowFrame {
    background-color: var(--bg-card);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-sm);
    padding: 4px 8px;
}

QFrame.RuleRowFrame:hover {
    background-color: var(--bg-hover);
    border: 1px solid var(--border-default);
}

/* =========================================================================
 * ETIQUETAS TIPOGRÁFICAS Y BADGES
 * ========================================================================= */
QLabel.HeaderTitle {
    color: var(--text-primary);
    font-weight: bold;
    font-size: var(--font-size-title);
}

QLabel.HeaderSubtitle {
    color: var(--text-muted);
    font-size: var(--font-size-base);
}

QLabel.SectionTitle {
    color: var(--accent-teal);
    font-weight: bold;
    font-size: var(--font-size-md);
}

QLabel.FieldLabel {
    color: var(--text-primary);
    font-weight: bold;
    font-size: var(--font-size-base);
}

QLabel.MutedHint {
    color: var(--text-dim);
    font-size: var(--font-size-sm);
}

QLabel.EmptyNotice {
    color: var(--text-dim);
    font-style: italic;
    padding: 12px;
    font-size: var(--font-size-base);
}

QLabel.StatusOk {
    color: var(--success);
    font-size: var(--font-size-sm);
    font-weight: 600;
}

QLabel.MetricCard {
    background-color: var(--bg-surface-elevated);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-md);
    padding: 12px 8px;
    color: var(--text-primary);
}

QLabel.ReportChip {
    background-color: var(--bg-hover);
    color: var(--text-muted);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-pill);
    padding: 4px 10px;
    font-size: var(--font-size-xs);
    font-weight: bold;
}

QLabel.ReportChip[active="true"] {
    background-color: var(--accent-teal-dim);
    color: var(--accent-teal);
    border-color: var(--accent-teal);
}

/* Asistente lateral por pasos */
QFrame.StepNavigator {
    background-color: var(--bg-surface);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-md);
}

QPushButton.StepCard {
    background-color: var(--bg-surface-elevated);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-md);
    color: var(--text-secondary);
    text-align: left;
    padding: 12px 14px;
    min-height: 58px;
    font-size: var(--font-size-sm);
    font-weight: normal;
}

QPushButton.StepCard:hover {
    border-color: var(--border-highlight);
    background-color: var(--bg-hover);
    color: var(--text-primary);
}

QPushButton.StepCard[current="true"] {
    background-color: var(--brand-primary-dim);
    border: 1px solid var(--brand-primary);
    color: var(--text-primary);
    font-weight: bold;
}

QPushButton.StepCard:checked {
    background-color: var(--brand-primary-dim);
    border: 1px solid var(--brand-primary);
}

QLabel#timerBadge {
    background-color: var(--bg-input);
    color: var(--accent-teal);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-sm);
    padding: 3px 8px;
    font-family: Consolas, 'Cascadia Code', monospace;
    font-weight: bold;
    font-size: var(--font-size-base);
}

/* =========================================================================
 * CAMPOS DE ENTRADA (QLineEdit) Y DROP TARGETS
 * ========================================================================= */
QLineEdit {
    background-color: var(--bg-input);
    color: var(--text-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-sm);
    padding: 7px 10px;
    selection-background-color: var(--brand-primary);
    selection-color: #FFFFFF;
}

QLineEdit:hover {
    border: 1px solid var(--border-highlight);
    background-color: var(--bg-input-hover);
}

QLineEdit:focus {
    border: 1px solid var(--border-focus);
    background-color: var(--bg-input-focus);
}

QLineEdit:disabled {
    background-color: var(--bg-surface);
    color: var(--text-dim);
    border-color: var(--border-subtle);
}

/* Estado de Arrastre Activo (Drag & Drop) */
QLineEdit[dragOver="true"] {
    border: 2px dashed var(--border-drag);
    background-color: var(--bg-drag-over);
    color: var(--text-primary);
}

/* =========================================================================
 * MENÚS DESPLEGABLES (QComboBox)
 * ========================================================================= */
QComboBox {
    background-color: var(--bg-input);
    color: var(--text-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-sm);
    padding: 6px 12px;
    min-height: 24px;
}

QComboBox:hover {
    border: 1px solid var(--border-highlight);
    background-color: var(--bg-input-hover);
}

QComboBox:focus {
    border: 1px solid var(--border-focus);
    background-color: var(--bg-input-focus);
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border-left: 1px solid var(--border-default);
    border-top-right-radius: var(--radius-sm);
    border-bottom-right-radius: var(--radius-sm);
}

QComboBox::down-arrow {
    image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='%23CBD5E1' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><polyline points='6 9 12 15 18 9'/></svg>");
    width: 12px;
    height: 12px;
}

QComboBox QAbstractItemView {
    background-color: var(--bg-surface);
    color: var(--text-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-sm);
    selection-background-color: var(--brand-primary);
    selection-color: #FFFFFF;
    padding: 4px;
    outline: 0px;
}

QComboBox:disabled {
    background-color: var(--bg-surface);
    color: var(--text-dim);
    border-color: var(--border-subtle);
}

/* =========================================================================
 * SELECTORES NUMÉRICOS (QSpinBox)
 * ========================================================================= */
QSpinBox {
    background-color: var(--bg-input);
    color: var(--text-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-sm);
    padding: 5px 8px;
    min-height: 22px;
}

QSpinBox:hover {
    border: 1px solid var(--border-highlight);
}

QSpinBox:focus {
    border: 1px solid var(--border-focus);
    background-color: var(--bg-input-focus);
}

QSpinBox:disabled {
    background-color: var(--bg-surface);
    color: var(--text-dim);
    border-color: var(--border-subtle);
}

QSpinBox::up-button, QSpinBox::down-button {
    background-color: var(--bg-hover);
    border: 1px solid var(--border-default);
    width: 18px;
}

QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background-color: var(--brand-primary);
}

/* =========================================================================
 * CASILLAS DE VERIFICACIÓN (QCheckBox)
 * ========================================================================= */
QCheckBox {
    color: var(--text-secondary);
    spacing: 8px;
    font-size: 13px;
}

QCheckBox:hover {
    color: var(--text-primary);
}

QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border-radius: 3px;
    border: 1px solid var(--border-default);
    background-color: var(--bg-input);
}

QCheckBox::indicator:hover {
    border-color: var(--accent-teal);
}

QCheckBox::indicator:checked {
    background-color: var(--accent-teal);
    border: 1px solid var(--accent-teal);
    image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='white'><path d='M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z'/></svg>");
}

QCheckBox:disabled {
    color: var(--text-dim);
}

QCheckBox::indicator:disabled {
    background-color: var(--bg-surface);
    border-color: var(--border-subtle);
}

/* =========================================================================
 * BOTONES (QPushButton)
 * ========================================================================= */
QPushButton {
    background-color: var(--brand-primary);
    color: #FFFFFF;
    font-weight: bold;
    font-size: var(--font-size-base);
    border: 1px solid var(--brand-primary);
    border-radius: var(--radius-sm);
    padding: 7px 16px;
    min-height: 26px;
}

QPushButton:hover {
    background-color: var(--brand-primary-hover);
    border-color: var(--brand-primary-hover);
}

QPushButton:pressed {
    background-color: var(--brand-primary-active);
    border-color: var(--brand-primary-active);
}

QPushButton:disabled {
    background-color: var(--bg-surface);
    border-color: var(--border-subtle);
    color: var(--text-dim);
}

/* Botón de Acción Principal (Iniciar Pipeline) */
QPushButton.PrimaryAction {
    background-color: var(--brand-primary);
    border: 1px solid var(--brand-primary);
    color: #FFFFFF;
    font-size: var(--font-size-md);
    font-weight: bold;
    min-height: 40px;
    border-radius: var(--radius-sm);
}

QPushButton.PrimaryAction:hover {
    background-color: var(--brand-primary-hover);
    border-color: var(--brand-primary-hover);
}

QPushButton.PrimaryAction:pressed {
    background-color: var(--brand-primary-active);
    border-color: var(--brand-primary-active);
}

/* Botón Secundario / Buscar / Cambiar / Abrir */
QPushButton.SecondaryBtn {
    background-color: var(--bg-surface-elevated);
    border: 1px solid var(--border-default);
    color: var(--text-secondary);
    font-size: var(--font-size-base);
}

QPushButton.SecondaryBtn:hover {
    background-color: var(--bg-hover);
    border-color: var(--border-highlight);
    color: var(--text-primary);
}

/* Botón de Cancelación */
QPushButton#cancelButton {
    background-color: var(--danger);
    border: 1px solid var(--danger);
    color: #FFFFFF;
    font-size: var(--font-size-md);
    font-weight: bold;
    min-height: 40px;
}

QPushButton#cancelButton:hover {
    background-color: var(--danger-hover);
    border-color: var(--danger-hover);
}

QPushButton#cancelButton:pressed {
    background-color: var(--danger-active);
    border-color: var(--danger-active);
}

QPushButton#cancelButton:disabled {
    background-color: var(--bg-surface);
    border-color: var(--border-subtle);
    color: var(--text-dim);
}

/* =========================================================================
 * PESTAÑAS (QTabWidget y QTabBar)
 * ========================================================================= */
QTabWidget::pane {
    border: 1px solid var(--border-default);
    background-color: var(--bg-surface);
    border-radius: var(--radius-md);
    top: -1px;
}

QTabBar::tab {
    background-color: var(--bg-app);
    color: var(--text-muted);
    padding: 10px 26px;
    min-width: 190px;
    min-height: 28px;
    border-top-left-radius: var(--radius-md);
    border-top-right-radius: var(--radius-md);
    margin-right: 4px;
    border: 1px solid var(--border-subtle);
    border-bottom: none;
    font-size: var(--font-size-base);
    font-weight: 500;
}

QTabBar::tab:hover {
    color: var(--text-primary);
    background-color: var(--bg-hover);
}

QTabBar::tab:selected {
    background-color: var(--bg-surface);
    color: var(--text-primary);
    font-weight: bold;
    border-top: 3px solid var(--accent-teal);
    border-left: 1px solid var(--border-default);
    border-right: 1px solid var(--border-default);
    border-bottom: 1px solid var(--bg-surface);
}

/* =========================================================================
 * LISTAS DE ELEMENTOS (QListWidget)
 * ========================================================================= */
QListWidget {
    background-color: var(--bg-input);
    color: var(--text-primary);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-md);
    padding: 8px;
    outline: 0;
}

QListWidget:disabled {
    background-color: var(--bg-surface);
    color: var(--text-dim);
    border-color: var(--border-subtle);
}

QListWidget::item {
    background-color: transparent;
    color: var(--text-primary);
    padding: 8px 10px;
    border-radius: var(--radius-sm);
    margin-bottom: 3px;
}

QListWidget::item:hover {
    background-color: var(--bg-hover);
    color: #FFFFFF;
}

QListWidget::item:selected {
    background-color: var(--bg-selected);
    color: #FFFFFF;
    font-weight: bold;
    border: 1px solid var(--border-highlight);
}

QListWidget::indicator {
    width: 18px;
    height: 18px;
    border-radius: 3px;
    border: 1px solid var(--border-default);
    background-color: var(--bg-card);
}

QListWidget::indicator:hover {
    border-color: var(--accent-teal);
}

QListWidget::indicator:checked {
    background-color: var(--accent-teal);
    border: 1px solid var(--accent-teal);
    image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='white'><path d='M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z'/></svg>");
}

/* =========================================================================
 * BARRA DE PROGRESO (QProgressBar)
 * ========================================================================= */
QProgressBar {
    background-color: var(--bg-input);
    border: 1px solid var(--border-default);
    border-radius: var(--radius-md);
    text-align: center;
    color: var(--text-primary);
    font-weight: bold;
    min-height: 22px;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 var(--brand-primary), stop:1 var(--accent-teal));
    border-radius: 6px;
}

/* =========================================================================
 * BARRAS DE DESPLAZAMIENTO (QScrollBar)
 * ========================================================================= */
QScrollBar:vertical {
    border: none;
    background: var(--bg-surface);
    width: 10px;
    margin: 0px;
    border-radius: 5px;
}

QScrollBar::handle:vertical {
    background: var(--border-highlight);
    min-height: 25px;
    border-radius: 5px;
}

QScrollBar::handle:vertical:hover {
    background: var(--accent-teal);
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background: var(--bg-surface);
    height: 10px;
    margin: 0px;
    border-radius: 5px;
}

QScrollBar::handle:horizontal {
    background: var(--border-highlight);
    min-width: 25px;
    border-radius: 5px;
}

QScrollBar::handle:horizontal:hover {
    background: var(--accent-teal);
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* =========================================================================
 * TOOLTIPS Y CUADROS DE DIÁLOGO
 * ========================================================================= */
QToolTip {
    background-color: var(--bg-card);
    color: var(--text-primary);
    border: 1px solid var(--border-highlight);
    border-radius: var(--radius-sm);
    padding: 5px 8px;
    font-size: 12px;
}

QMessageBox {
    background-color: var(--bg-surface);
}

QMessageBox QLabel {
    color: var(--text-primary);
}
"""

# =============================================================================
# MOTOR DE COMPILACIÓN DE VARIABLES CSS
# =============================================================================
def compile_qss(template_qss: str, custom_vars: Optional[Dict[str, str]] = None) -> str:
    """
    Compila una hoja de estilos que usa variables CSS (:root y var(--variable))
    a una sintaxis pura de QSS que PyQt5 puede interpretar sin errores.

    Args:
        template_qss: Cadena con el contenido CSS que incluye :root y var(--...)
        custom_vars: Diccionario opcional para sobrescribir o añadir variables CSS

    Returns:
        Cadena QSS final sin variables ni bloques :root.
    """
    # 1. Combinar variables base con variables personalizadas
    variables = dict(CSS_VARIABLES)
    if custom_vars:
        variables.update(custom_vars)

    # 2. Extraer variables definidas dentro de bloques :root { ... } en la misma hoja
    root_pattern = re.compile(r':root\s*\{([^}]+)\}', re.MULTILINE | re.DOTALL)
    var_decl_pattern = re.compile(r'(--[\w-]+)\s*:\s*([^;]+);')

    for match in root_pattern.finditer(template_qss):
        root_content = match.group(1)
        for var_match in var_decl_pattern.finditer(root_content):
            name = var_match.group(1).strip()
            val = var_match.group(2).strip()
            variables[name] = val

    # 3. Eliminar los bloques :root de la hoja para que Qt no falle al analizarlos
    compiled = root_pattern.sub('', template_qss)

    # 4. Sustituir recursivamente las funciones var(--nombre, fallback)
    var_usage_pattern = re.compile(r'var\(\s*(--[\w-]+)\s*(?:,\s*([^)]+))?\)')

    max_iterations = 10
    iteration = 0
    while var_usage_pattern.search(compiled) and iteration < max_iterations:
        def _replace_var(m):
            var_name = m.group(1).strip()
            fallback = m.group(2).strip() if m.group(2) else ""
            return variables.get(var_name, fallback if fallback else m.group(0))

        compiled = var_usage_pattern.sub(_replace_var, compiled)
        iteration += 1

    return compiled


def get_app_stylesheet(theme: str = "dark", custom_vars: Optional[Dict[str, str]] = None) -> str:
    """Genera la hoja de estilos completa compilada para la aplicación según el tema ('dark' o 'light')."""
    base_vars = LIGHT_THEME_VARIABLES if theme.lower() == "light" else DARK_THEME_VARIABLES
    merged_vars = dict(base_vars)
    if custom_vars:
        merged_vars.update(custom_vars)
    return compile_qss(DEFAULT_THEME_CSS, merged_vars)
