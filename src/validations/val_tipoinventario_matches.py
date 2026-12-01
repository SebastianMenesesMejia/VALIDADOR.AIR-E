from dataclasses import dataclass, field
import pandas as pd
from lib.enums import Formats, InventoriesColumn
from lib.functions import get_file_year_index, resolve_column
from src.asset_inventories import AssetInventory

from src.validation_system import (
	BaseValidation,
	ValidationParams, EmptyValidationParams,
	ValidationFailure,
	ValidationType, Severity,
	RuleMetadata
)
from src.asset_inventories import AssetInventoriesCollection

@dataclass
class TipoInventarioMatchesParams(ValidationParams):
	"""Parámetros para validar que el Tipo de Inventario corresponda a su origen histórico."""
	inventories_source: AssetInventoriesCollection
	current_format: Formats
	start_year: int
	end_year: int
	h_start_year: int
	h_end_year: int
	iua_column_name: str | list[str] = field(default_factory=lambda: ['IUA ajustado', 'IUA'])
	tipo_inv_column_name: str | list[str] = field(default_factory=lambda: ['Tipo de Inventario', 'Tipo inventario'])
	eval_year_column_name: str | list[str] = AssetInventory.CUSTOM_YEAR_COLUMN_NAME
	op_column_name: str | list[str] = 'Operación'
	
	# Listas de valores permitidos según la fuente histórica
	allowed_bra0: list[str] = field(default_factory=lambda: ['CRI', 'CRIN', 'CRINR', 'CRIFO'])
	allowed_inva: list[str] = field(default_factory=lambda: ['INVA', 'INVTR', 'BRAEN'])

class TipoInventarioMatchesValidation(BaseValidation):
	def __init__(self):
		super().__init__(
			name='Correspondencia Tipo Inventario',
			v_type=ValidationType.INTERTABLE, 
			severity=Severity.ERROR
		)

	def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
		if not isinstance(params, TipoInventarioMatchesParams):
			raise TypeError(f"[{self.name}] Se esperaba '{TipoInventarioMatchesParams.__name__}'") 

		tipo_inv_col = resolve_column(df, params.tipo_inv_column_name)
		iua_col = resolve_column(df, params.iua_column_name)
		eval_year_col = resolve_column(df, params.eval_year_column_name)
		op_col = resolve_column(df, params.op_column_name)

		if df.empty or not tipo_inv_col or not iua_col or not eval_year_col or not op_col:
			return []

		# 1. Columna temporal para rastrear cuáles IUAs ya encontramos en el pasado
		tracking = pd.Series('PENDIENTE', index=df.index, dtype=str)
		
		invalid_indices = []

		# 2. Limpieza de las columnas actuales
		current_tipos_clean = df[tipo_inv_col].astype(str).str.strip().str.upper()
		current_iuas_clean = df[iua_col].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)  

		# 3. Bucle Principal: Iteramos por cada año (eval_year) presente en el DataFrame
		start_year_idx = get_file_year_index(params.start_year)
		end_year_idx = get_file_year_index(params.end_year)
		start_hist_idx = get_file_year_index(params.h_start_year)
		end_hist_idx = get_file_year_index(params.h_end_year)

		for eval_year in range(start_year_idx, end_year_idx + 1):

			# 4. Bucle Retrospectivo Semántico: Buscamos en los históricos hacia atrás
			for target_year in range(eval_year - 1, start_hist_idx -1, -1):
				# Si el año que vamos a buscar es mayor al límite superior histórico, lo saltamos
				if target_year > end_hist_idx:
					continue
				
				# Filtramos los pendientes de ESE año evaluado específicamente
				pending_mask = (df[eval_year_col] == eval_year) & (tracking == 'PENDIENTE')

				if not pending_mask.any():
					break  # Si ya encontramos todos los de este año, rompemos y pasamos al siguiente año

				# --- EXTRACCIÓN O(1) MEDIANTE LLAVES ---
				if target_year == 0:
					hist_inv = params.inventories_source.bra0.get(0)
					is_bra0 = True
				else:
					hist_inv = params.inventories_source.inva.get(target_year)
					is_bra0 = False

				# Si el archivo de ese año no fue instanciado o no existe, saltamos
				if not hist_inv:
					continue

				try:
					df_hist = hist_inv.get_data(params.current_format)
				except Exception:
					continue

				# --- NUEVO: ASIGNACIÓN DINÁMICA DE COLUMNA BASADA EN EXISTENCIA ---
				hist_iua_col = resolve_column(df_hist, [iua_col, "IUA"])

				if df_hist.empty or not hist_iua_col:
					continue

				# Chequeamos existencia de la columna usando la variable dinámica
				if df_hist.empty or hist_iua_col not in df_hist.columns:
					continue
						
				# --- FILTRO POR COLUMNA 'OPERACIÓN' ---
				if op_col and op_col in df_hist.columns:
					operacion_clean = df_hist[op_col].astype(str).str.strip().str.upper()
					
					if is_bra0:
						# Regla BRA0: Se descarta estrictamente lo marcado como 'N'
						valid_operation_mask = operacion_clean != "N"
					else:
						# Regla INVA: Únicamente se admiten explícitamente los 'S'
						valid_operation_mask = operacion_clean == "S"
							
					df_hist = df_hist[valid_operation_mask]
					
					if df_hist.empty:
						continue
				# ---------------------------------------------

				# Extraemos de la columna correspondiente ("IUA" o "IUA ajustado")
				hist_iuas = set(df_hist[hist_iua_col].astype(str).str.strip().str.replace(r'\.0$', '', regex=True))
				pending_iuas = current_iuas_clean[pending_mask]
				
				found_mask = pending_iuas.isin(hist_iuas)

				if found_mask.any():
					# Índices exactos de las filas que encontramos en la historia
					found_indices = pending_iuas[found_mask].index
				
					# 5. Determinamos la regla según el origen
					allowed_list = params.allowed_bra0 if is_bra0 else params.allowed_inva
					
					# Extraemos los Tipos de Inventario reportados actualmente para estas filas
					tipos_to_check = current_tipos_clean.loc[found_indices]
					
					# Filtramos los que NO están en la lista permitida
					mismatched_mask = ~tipos_to_check.isin(allowed_list)
					mismatched_indices = found_indices[mismatched_mask]

					invalid_indices.extend(mismatched_indices)

					# Marcamos como 'EVALUADO' todos los que encontramos para no buscarlos más atrás
					tracking.loc[found_indices] = 'EVALUADO'

		# 7. Generación de los objetos de fallo
		return [
			ValidationFailure(
				row_index=idx,
				rule_name=self.name,
				message=f"El '{tipo_inv_col}' no corresponde al formato de INVA o BRA0 donde nace el activo.",
				severity=self.default_severity
			)
			for idx in invalid_indices
		]  

# =========================================================================
# METADATA DE CONFIGURACIÓN
# =========================================================================
TIPOINVENTARIO_MATCHES_META = RuleMetadata(
	label='Correspondencia Tipo Inventario',
	default_col='Correspondencia Tipo Inventario',
	rule_class=TipoInventarioMatchesValidation,
	build_params=lambda env: TipoInventarioMatchesParams(
		inventories_source=env["inventories_source"],
		current_format=env["current_format"],
		start_year=env["eval_start"],
		end_year=env["eval_end"],
		h_start_year=env["hist_start"],
		h_end_year=env["hist_end"],
		iua_column_name=InventoriesColumn.IUA.value,
		tipo_inv_column_name=InventoriesColumn.TIPO_INVENTARIO.value,
		op_column_name=InventoriesColumn.OPERACION.value
	)
)
