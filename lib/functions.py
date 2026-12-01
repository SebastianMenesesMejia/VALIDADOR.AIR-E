import pandas as pd
import openpyxl
from tqdm import tqdm
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.utils import get_column_letter
from lib.enums import ValidationColumnNames, Formats, BASE_YEAR
import os
import sys
from lib.enums import ValidationStates
from src.validation_system import ValidationFailure

def get_file_year_index(year):
	"""Obtiene el indice del año que se le pase (2020 es el indice 0)"""
	try:
		file_year = int(year)
		index = file_year - BASE_YEAR

		return max(0, index)
	except TypeError as e:
		tqdm.write('Tipo inválido')
		return None

def resource_path(relative_path: str) -> str:
  """Obtiene la ruta absoluta para recursos, compatible con desarrollo local y PyInstaller."""
  if hasattr(sys, '_MEIPASS'):
    return os.path.join(sys._MEIPASS, relative_path)
  return os.path.join(os.path.abspath('.'), relative_path)

from decimal import Decimal, InvalidOperation
from typing import Sequence

import pandas as pd

def resolve_column(
  df: pd.DataFrame, 
  candidates: str | Sequence[str] | None
) -> str | None:
  """Retorna el primer nombre de columna que efectivamente existe en el DataFrame.
  
  Mantiene la prioridad del orden declarado en la lista. Si recibe un string,
  lo evalúa directamente.
  """
  if not candidates:
    return None
  
  if isinstance(candidates, str):
    return candidates if candidates in df.columns else None
  
  return next((c for c in candidates if c in df.columns), None)

def normalize_reference_code(value: object, *, numeric: bool = False) -> str:
  """Normalizes reference codes while preserving leading zeros unless numeric."""
  if pd.isna(value):
    return ""
  normalized = str(value).strip().upper()
  if not numeric or not normalized:
    return normalized
  try:
    number = Decimal(normalized)
  except InvalidOperation:
    return normalized
  if number.is_finite() and number == number.to_integral_value():
    return str(int(number))
  return normalized


def resolve_all_columns(
  df: pd.DataFrame, 
  candidates: str | Sequence[str] | None
) -> list[str]:
  """Retorna todas las columnas que existen en el DataFrame dentro del pool de candidatos.
  
  Ideal para validaciones que deben correr sobre varias columnas a la vez
  (por ejemplo, evaluar simultáneamente 'IUA', 'IUA ajustado' e 'IUA elemento').
  """
  if not candidates:
    return []
  
  if isinstance(candidates, str):
    return [candidates] if candidates in df.columns else []
  
  # Preserva el orden y elimina duplicados accidentales
  seen = set()
  result = []
  for col in candidates:
    if col in df.columns and col not in seen:
      seen.add(col)
      result.append(col)
      
  return result

def standardize_columns(
	df: pd.DataFrame, 
	column_mapping: dict, 
	type_schema: dict = None
) -> pd.DataFrame:
	"""
	Estandariza los nombres de las columnas de un DataFrame y, opcionalmente,
	aplica un esquema estricto de tipos de datos (casting).
	"""
	# 1. Hacer una copia para evitar mutar el DataFrame original por referencia
	df_std = df.copy()
	
	# 2. Renombrar las columnas según tu mapeo tradicional
	df_std = df_std.rename(columns=column_mapping)
	
	# 3. Si se proporciona un esquema de tipos, aplicarlo de forma segura
	if type_schema:
		# Filtramos el JSON para quedarnos solo con las columnas que sí existen en este Excel
		tipos_presentes = {
			col: tipo for col, tipo in type_schema.items() if col in df_std.columns
		}
		
		# Propagar tipo a columnas presentes que sean alias configurados de algún concepto en el esquema
		try:
			from lib.enums import InventoriesColumn
			for member in InventoriesColumn:
				aliases = member.value if isinstance(member.value, list) else [member.value]
				schema_key = next((a for a in aliases if a in type_schema), None)
				if schema_key:
					tipo_esperado = type_schema[schema_key]
					for alias in aliases:
						if alias in df_std.columns and alias not in tipos_presentes:
							tipos_presentes[alias] = tipo_esperado
		except Exception:
			pass

		for column, expected_type in tipos_presentes.items():
			try:
				if expected_type == "int":
					values = pd.to_numeric(df_std[column], errors="raise")
					if (values.dropna() % 1 != 0).any():
						raise ValueError("el valor contiene una parte decimal")
					df_std[column] = values.astype("Int64")
				elif expected_type == "float":
					df_std[column] = pd.to_numeric(
						df_std[column], errors="raise"
					).astype("Float64")
				elif expected_type == "str":
					df_std[column] = df_std[column].astype("string")
				else:
					df_std[column] = df_std[column].astype(expected_type)
			except (TypeError, ValueError, OverflowError) as exc:
				print(
					f"Advertencia: no se pudo convertir la columna {ascii(column)} "
					f"a {ascii(expected_type)} ({ascii(str(exc))}); "
					"se conservan sus valores originales."
				)
					
	return df_std


def reorder_validation_columns(df: pd.DataFrame) -> pd.DataFrame:
	"""
	Detecta las columnas de validación usando el Enum ValidationColumnNames
	y las mueve al final del DataFrame en el orden en que están definidas.
	"""
	# Extraemos los strings reales del Enum
	val_cols_names = [col.value for col in ValidationColumnNames]
	
	# Identificamos cuáles de esas columnas de validación están realmente presentes en el df
	val_cols_present = [col for col in val_cols_names if col in df.columns]
	
	# Todas las demás columnas que no son de validación
	normal_cols = [col for col in df.columns if col not in val_cols_present]
	
	# Reordenamos uniendo ambas listas
	return df[normal_cols + val_cols_present]


def add_validation_detailed_column(
	df: pd.DataFrame,
	failures: list[ValidationFailure], 
	rule_name: str, 
	val_column_name: str,
	correct_label: str = ValidationStates.CORRECTO.value
) -> None:
    """
    Agrega una columna al DataFrame indicando el resultado de una regla específica.
    En caso de error, inserta la severidad del fallo.
    Modifica el DataFrame 'in-place' para máximo rendimiento en memoria.
    """
    # 1. Inicializamos toda la columna como correcta (ej. 'CUMPLE')
    df[val_column_name] = correct_label
    
    # 2. Filtramos únicamente los fallos correspondientes a esta regla
    fallos_regla = [f for f in failures if f.rule_name == rule_name]
    
    # 3. Si se encontraron fallos, procedemos a inyectarlos
    if fallos_regla:
			# Extraemos los índices y el valor exacto de la severidad para cada fallo
      filas_con_error = [f.row_index for f in fallos_regla]
      severidades = [f.severity.value for f in fallos_regla]
			
      # 4. Asignación vectorizada: Pandas mapeará automáticamente cada índice con su severidad
      df.loc[filas_con_error, val_column_name] = severidades

import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, NamedStyle
from openpyxl.utils import get_column_letter

def style_all_excel_sheets(
	file_or_wb: str | openpyxl.Workbook, 
	val_cols_names: list = None, 
	accounting_cols: list = None
):
	"""
	Aplica estilos corporativos, alineación centrada en ambos ejes y formatos de contabilidad
	a un archivo Excel o Workbook de openpyxl existente.

	Optimizado para alto rendimiento mediante NamedStyles, formateo columnar,
	muestreo rápido de dimensiones y soporte directo para Workbooks en memoria.
	"""
	val_cols_set = set(val_cols_names) if val_cols_names else set()
	
	if accounting_cols is None:
		accounting_set = {
			'VALOR INSTALADO [Pesos dic 2017]',
			'VALOR UNITARIO [Pesos/MVA dic 2017]',
			'BRAFO', 'BRAFO N4', 'BRAFO N3', 'BRAFO N2',
			'RCBIAFO', 'RCBIAFO N4', 'RCBIAFO N3', 'RCBIAFO N2',
			'RCNAFO', 'RCNAFO N4', 'RCNAFO N3', 'RCNAFO N2',
			'BRAFO TNT', 'RCBIAFO TNT', 'RCNAFO TNT', 'CR',
			'INVR', 'INVR N4', 'INVR N3', 'INVR N2',
			'INVTR_RP', 'INVTR_RP N4', 'INVTR_RP N3', 'INVTR_RP N2',
			'INVR_RP', 'INVR TNT', 'INVR_RP TNT', 'INVTR_RP TNT'
		}
	else:
		accounting_set = set(accounting_cols)
		
	is_path = isinstance(file_or_wb, (str, os.PathLike))
	wb = openpyxl.load_workbook(file_or_wb) if is_path else file_or_wb
	
	# =========================================================================
	# 1. ESTILO BASE A NIVEL DE LIBRO (Normal Style)
	# =========================================================================
	for s in wb._named_styles:
		if s.name == 'Normal':
			s.font = Font(name="Tahoma", size=10)
			s.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

	# Estilos y Fills de Encabezados
	validation_fill = PatternFill(start_color="2A4B7C", end_color="2A4B7C", fill_type="solid")
	electric_blue_fill = PatternFill(start_color="0070C0", end_color="0070C0", fill_type="solid")
	header_font_white = Font(name="Tahoma", size=10, bold=True, color="FFFFFF")
	header_font = Font(name="Tahoma", size=10, bold=True)
	header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

	accounting_format = '_($* #,##0.00_);_($* (#,##0.00);_($* "-"??_);_(@_)'

	# NamedStyles corporativos precompilados (asignan todas las propiedades en 1 solo paso)
	STYLE_BODY = "corpo_center_body"
	STYLE_ACCT = "corpo_center_accounting"

	if STYLE_BODY not in wb.named_styles:
		wb.add_named_style(NamedStyle(
			name=STYLE_BODY,
			font=Font(name="Tahoma", size=10),
			alignment=Alignment(horizontal="center", vertical="center", wrap_text=True)
		))

	if STYLE_ACCT not in wb.named_styles:
		wb.add_named_style(NamedStyle(
			name=STYLE_ACCT,
			font=Font(name="Tahoma", size=10),
			alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
			number_format=accounting_format
		))

	MAX_COLUMN_WIDTH = 90
	PADDING_WIDTH = 3
	ROW_HEIGHT_PER_LINE = 15

	# =========================================================================
	# 2. APLICACIÓN DE ESTILOS POR PESTAÑA
	# =========================================================================
	for ws in wb.worksheets:
		max_col = ws.max_column
		max_row = ws.max_row
		
		if max_row <= 1:
			continue
		ws.auto_filter.ref = ws.dimensions

		# Fijar alto estándar global en la hoja (0 ms de CPU)
		ws.sheet_format.defaultRowHeight = 15.0
		ws.sheet_format.customHeight = True

		col_widths = {}
		unidad_operativa_idx = None
		accounting_col_indices = set()
		multiline_candidate_cols = []

		# A. Encabezados (Fila 1) e identificación de columnas especiales
		for col_idx in range(1, max_col + 1):
			cell = ws.cell(row=1, column=col_idx)
			val_str = str(cell.value).strip() if cell.value is not None else ""
			col_widths[col_idx] = len(val_str)

			if val_str == "Unidad operativa":
				unidad_operativa_idx = col_idx

			if val_str in accounting_set:
				accounting_col_indices.add(col_idx)

			val_upper = val_str.upper()
			if any(k in val_upper for k in ("DETALLE", "ERROR", "OBSERV", "MENSAJE", "DESCRIP", "FALLO")):
				multiline_candidate_cols.append(col_idx)

			# Estilo encabezado
			cell.alignment = header_alignment
			if val_str in val_cols_set:
				cell.fill = validation_fill
				cell.font = header_font_white
			elif unidad_operativa_idx and col_idx >= unidad_operativa_idx:
				cell.fill = electric_blue_fill
				cell.font = header_font_white
			else:
				cell.font = header_font

		# B. Formateo masivo por columnas (Centrado en ambos ejes + Contabilidad)
		for col_idx in range(1, max_col + 1):
			target_style = STYLE_ACCT if col_idx in accounting_col_indices else STYLE_BODY
			for col_cells in ws.iter_cols(min_col=col_idx, max_col=col_idx, min_row=2, max_row=max_row):
				for cell in col_cells:
					cell.style = target_style

		# C. Muestreo inteligente de anchos (primeras 100 filas) con values_only
		sample_max = min(max_row, 100)
		for row in ws.iter_rows(min_row=2, max_row=sample_max, min_col=1, max_col=max_col, values_only=True):
			for col_idx, val in enumerate(row, start=1):
				if val is not None:
					v_str = str(val)
					if '\n' in v_str:
						max_line = max(len(l) for l in v_str.split('\n'))
						if max_line > col_widths[col_idx]:
							col_widths[col_idx] = max_line
					else:
						v_len = len(v_str)
						if v_len > col_widths[col_idx]:
							col_widths[col_idx] = v_len

		# D. Asignar anchos de columnas
		for col_idx, width in col_widths.items():
			col_letter = get_column_letter(col_idx)
			extra_padding = 4 if col_idx in accounting_col_indices else PADDING_WIDTH
			final_width = min(width + extra_padding, MAX_COLUMN_WIDTH)
			ws.column_dimensions[col_letter].width = max(final_width, 12)

		# E. Asignar altos de fila solo a aquellas con saltos de línea (en columnas candidatas)
		if not multiline_candidate_cols:
			multiline_candidate_cols = [c for c in range(1, max_col + 1) if c not in accounting_col_indices]

		for col_idx in multiline_candidate_cols:
			for col_vals in ws.iter_cols(min_col=col_idx, max_col=col_idx, min_row=2, max_row=max_row, values_only=True):
				for r_offset, val in enumerate(col_vals, start=2):
					if val and isinstance(val, str) and '\n' in val:
						num_lines = val.count('\n') + 1
						if num_lines > 1:
							current_h = ws.row_dimensions[r_offset].height or 15.0
							ws.row_dimensions[r_offset].height = max(current_h, num_lines * ROW_HEIGHT_PER_LINE)

	if is_path:
		wb.save(file_or_wb)
		wb.close()
