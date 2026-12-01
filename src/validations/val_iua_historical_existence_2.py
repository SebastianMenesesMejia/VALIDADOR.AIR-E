from dataclasses import dataclass, field
import pandas as pd
from tqdm import tqdm
from lib.enums import Formats, ValidationColumnNames, InventoriesColumn, AssetInventoryType
from lib.functions import get_file_year_index, resolve_column

from src.asset_inventories import AssetInventoriesCollection
from src.validation_system import (
	BaseValidation,
	ValidationParams, EmptyValidationParams,
	ValidationFailure,
	ValidationType, Severity,
	RuleMetadata
)

# ----------------------------------------------------------------------------
# HELPER: Extracción Flexible Priorizada
# ----------------------------------------------------------------------------
def extract_prioritized_series(df: pd.DataFrame, candidates: str | list[str]) -> pd.Series:
	"""Consolida candidatos fila por fila respetando el orden de prioridad."""
	if isinstance(candidates, str):
		candidates = [candidates]

	existing = [c for c in candidates if c in df.columns]
	if not existing:
		return pd.Series('', index=df.index, dtype=str)

	sub_df = df[existing].copy()
	for c in existing:
		clean_col = sub_df[c].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
		sub_df[c] = clean_col.replace(['', 'nan', 'None', 'NAN', '<NA>', 'nat', 'NaT', '-', '.'], pd.NA)

	prioritized = sub_df.bfill(axis=1).iloc[:, 0]
	return prioritized.fillna('').astype(str)


# ----------------------------------------------------------------------------
# 1. FUNCIÓN DE EXCEPCIONES (Rescate Histórico)
# ----------------------------------------------------------------------------
def patch_brafo_historical_exceptions(
	df_consolidated: pd.DataFrame,
	failures: list[ValidationFailure],
	inventories_source: AssetInventoriesCollection,
	current_format: Formats,
	eval_iua_candidates: list[str] = None,
	hist_iua_candidates: list[str] = None,
	iua_candidates: list[str] = None,
	op_column_name: str = 'Operación'
) -> list[ValidationFailure]:
	"""Aplica parches excepcionales de rescate histórico sobre la lista de fallos."""
	if not failures:
		return []

	eval_iua_candidates = eval_iua_candidates or iua_candidates or ['IUA ajustado', 'IUA']
	hist_iua_candidates = hist_iua_candidates or ['IUA ajustado', 'IUA']

	exception_mapping = {
		Formats.formato9_UC_equipos_SE.name: [Formats.formato6_UC_SE, Formats.formato8_UC_eq_linea],
		Formats.formato10_CC.name: [Formats.formato6_UC_SE, Formats.formato9_UC_equipos_SE]
	}

	if current_format.name not in exception_mapping:
		return failures

	fallback_formats = exception_mapping[current_format.name]

	# Extraer de forma priorizada los IUA de las filas con fallos
	pending_row_indices = [f.row_index for f in failures]
	df_pending = df_consolidated.loc[pending_row_indices]
	s_pending_iuas = extract_prioritized_series(df_pending, eval_iua_candidates)
	s_pending_iuas = s_pending_iuas[s_pending_iuas != '']

	if s_pending_iuas.empty:
		return failures

	historical_pool_set = set()

	for fallback_format in fallback_formats:
		# 1. Búsqueda en BRA0
		for bra0_inv in inventories_source.bra0.values():
			try:
				df_bra0 = bra0_inv.get_data(fallback_format)
				if df_bra0.empty:
					continue

				resolved_op = resolve_column(df_bra0, op_column_name) if op_column_name else None
				if resolved_op and resolved_op in df_bra0.columns:
					s_op = df_bra0[resolved_op].astype(str).str.strip().str.upper()
					df_bra0 = df_bra0[s_op != "N"]
				
				if not df_bra0.empty:
					hist_series = extract_prioritized_series(df_bra0, hist_iua_candidates)
					valid_iuas = hist_series[hist_series != '']
					historical_pool_set.update(valid_iuas.to_numpy().flatten())
			except Exception:
				continue

		# 2. Búsqueda en INVA
		for inva_inv in inventories_source.inva.values():
			try:
				df_inva = inva_inv.get_data(fallback_format)
				if df_inva.empty:
					continue

				resolved_op = resolve_column(df_inva, op_column_name) if op_column_name else None
				if resolved_op and resolved_op in df_inva.columns:
					s_op = df_inva[resolved_op].astype(str).str.strip().str.upper()
					df_inva = df_inva[s_op == "S"]
				
				if not df_inva.empty:
					hist_series = extract_prioritized_series(df_inva, hist_iua_candidates)
					valid_iuas = hist_series[hist_series != '']
					historical_pool_set.update(valid_iuas.to_numpy().flatten())
			except Exception:
				continue

	if not historical_pool_set:
		return failures

	rescued_mask = s_pending_iuas.isin(historical_pool_set)
	rescued_row_indices = set(s_pending_iuas[rescued_mask].index)

	return [f for f in failures if f.row_index not in rescued_row_indices]


# ----------------------------------------------------------------------------
# 2. FUNCIÓN CORE: Búsqueda Retrospectiva Anual
# ----------------------------------------------------------------------------
def validate_asset_inventory_historical_existence(
	inventories_source: AssetInventoriesCollection,
	format: Formats,
	year_idx: int,
	h_start_year: int,
	h_end_year: int,
	df_evaluated_AI: pd.DataFrame,
	eval_iua_candidates: list[str] = None,
	hist_iua_candidates: list[str] = None,
	iua_candidates: list[str] = None,
	op_column_name: str = 'Operación',
	rule_name: str = 'Existencia Histórica',
	severity: Severity = Severity.ERROR
) -> list[ValidationFailure]:
	"""Busca retrospectivamente la existencia combinando columnas IUA con prioridad."""
	if df_evaluated_AI.empty:
		return []

	# Candidatos a evaluar en el inventario actual
	if eval_iua_candidates is None:
		eval_iua_candidates = iua_candidates or ['IUA ajustado', 'IUA']
	elif isinstance(eval_iua_candidates, str):
		eval_iua_candidates = [eval_iua_candidates]

	# Candidatos donde buscar en el inventario histórico (IUA ajustado priorizado sobre IUA)
	if hist_iua_candidates is None:
		hist_iua_candidates = ['IUA ajustado', 'IUA']
	elif isinstance(hist_iua_candidates, str):
		hist_iua_candidates = [hist_iua_candidates]

	# Extracción priorizada en el DataFrame actual (fila por fila)
	s_pending_iuas = extract_prioritized_series(df_evaluated_AI, eval_iua_candidates)
	
	# Excluimos filas que no posean IUA en ninguna de las opciones (vacías o NaN)
	s_pending_iuas = s_pending_iuas[s_pending_iuas != '']

	if s_pending_iuas.empty:
		return []

	start_hist_idx = get_file_year_index(h_start_year)
	end_hist_idx = get_file_year_index(h_end_year)
	historical_reference_available = False

	for target_year in range(year_idx - 1, start_hist_idx - 1, -1):
		if target_year > end_hist_idx:
			continue

		if s_pending_iuas.empty:
			break  # Se encontraron todos

		if target_year == 0:
			hist_inv = inventories_source.bra0.get(0)
		else:
			hist_inv = inventories_source.inva.get(target_year)

		if not hist_inv:
			continue

		try:
			df_hist = hist_inv.get_data(format)
		except Exception:
			continue

		if df_hist.empty:
			continue

		# Filtrado por 'Operación'
		resolved_op = resolve_column(df_hist, op_column_name) if op_column_name else None
		if resolved_op and resolved_op in df_hist.columns:
			operacion_clean = df_hist[resolved_op].astype(str).str.strip().str.upper()
			valid_mask = (operacion_clean != "N") if target_year == 0 else (operacion_clean == "S")
			df_hist = df_hist[valid_mask]

		if df_hist.empty:
			continue

		# Extracción priorizada sobre el histórico (IUA ajustado -> IUA)
		hist_series = extract_prioritized_series(df_hist, hist_iua_candidates)
		hist_iuas_set = set(hist_series[hist_series != ''].to_numpy().flatten())
		if not hist_iuas_set:
			continue
		historical_reference_available = True

		found_mask = s_pending_iuas.isin(hist_iuas_set)
		s_pending_iuas = s_pending_iuas[~found_mask]

	found_col = resolve_column(df_evaluated_AI, eval_iua_candidates)
	col_repr = found_col if found_col else "/".join(eval_iua_candidates)
	failure_severity = severity if historical_reference_available else Severity.WARNING
	failure_message = (
		f"[{col_repr}] Debe existir en registros de INVA o BRA0 de años anteriores."
		if historical_reference_available
		else (
			f"No fue posible verificar [{col_repr}] porque no hay datos históricos "
			f"disponibles en el rango {h_start_year}–{h_end_year}."
		)
	)

	return [
		ValidationFailure(
			row_index=idx,
			rule_name=rule_name,
			message=failure_message,
			severity=failure_severity
		)
		for idx in s_pending_iuas.index
	]


# ----------------------------------------------------------------------------
# 3. CLASE INTEGRADORA Y METADATOS
# ----------------------------------------------------------------------------
@dataclass
class IUAHistoricalExistenceValidationParams(ValidationParams):
	inventories_source: AssetInventoriesCollection
	format: Formats
	start_year: int
	end_year: int
	h_start_year: int
	h_end_year: int
	eval_iua_column_name: str | list[str] | None = None
	hist_iua_column_name: str | list[str] = field(default_factory=lambda: ['IUA ajustado', 'IUA'])
	iua_column_name: str | list[str] | None = None  # Retrocompatibilidad
	exit_year_column_name: str | list[str] = 'Año salida operacion'
	op_column_name: str | list[str] = 'Operación'
	apply_exceptions: bool = True

class IUAHistoricalExistenceValidation(BaseValidation):
	def __init__(self, name: str = "IUA ajustado en BRA0 o INVA"):
		super().__init__(
			name=name,
			v_type=ValidationType.INTERTABLE,
			severity=Severity.ERROR
		)

	def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
		if not isinstance(params, IUAHistoricalExistenceValidationParams):
			raise TypeError(f"[{self.name}] Se esperaba 'IUAHistoricalExistenceValidationParams'")

		# Determinar candidatos evaluados (con soporte retrocompatible para iua_column_name)
		if params.eval_iua_column_name is not None:
			raw_eval = params.eval_iua_column_name
		elif params.iua_column_name is not None:
			raw_eval = params.iua_column_name
		else:
			raw_eval = ['IUA ajustado', 'IUA']

		eval_iua_candidates = (
			raw_eval if isinstance(raw_eval, list) else [raw_eval]
		)

		raw_hist = params.hist_iua_column_name or ['IUA ajustado', 'IUA']
		hist_iua_candidates = (
			raw_hist if isinstance(raw_hist, list) else [raw_hist]
		)

		op_col = resolve_column(df, params.op_column_name) or params.op_column_name

		all_failures = []
		start_year_idx = get_file_year_index(params.start_year)
		end_year_idx = get_file_year_index(params.end_year)

		for year_idx in range(start_year_idx, end_year_idx + 1):
			df_yearly = df[df['Año_Evaluado'] == year_idx]

			if df_yearly.empty:
				continue

			yearly_failures = validate_asset_inventory_historical_existence(
				inventories_source=params.inventories_source,
				format=params.format,
				year_idx=year_idx,
				df_evaluated_AI=df_yearly,
				h_start_year=params.h_start_year,
				h_end_year=params.h_end_year,
				eval_iua_candidates=eval_iua_candidates,
				hist_iua_candidates=hist_iua_candidates,
				op_column_name=op_col,
				rule_name=self.name,
				severity=self.default_severity
			)

			all_failures.extend(yearly_failures)

		if all_failures and params.apply_exceptions:
			all_failures = patch_brafo_historical_exceptions(
				df_consolidated=df,
				failures=all_failures,
				inventories_source=params.inventories_source,
				current_format=params.format,
				eval_iua_candidates=eval_iua_candidates,
				hist_iua_candidates=hist_iua_candidates,
				op_column_name=op_col
			)

		return all_failures


class IUAReemplazadoHistoricalExistenceValidation(IUAHistoricalExistenceValidation):
	"""Variante especializada para validar que los IUA remplazados en INVA hayan existido en inventarios previos."""
	def __init__(self, name: str = "IUA remplazado en BRA0 o INVA"):
		super().__init__(name=name)


# Alias para retrocompatibilidad
IuaHistoricalExistenceValidator = IUAHistoricalExistenceValidation

EXISTENCIA_HISTORICA_2_META = RuleMetadata(
	label="Existencia Histórica",
	default_col=ValidationColumnNames.IUA_EXISTENCE.value,
	rule_class=IUAHistoricalExistenceValidation,
	build_params=lambda env: IUAHistoricalExistenceValidationParams(
		inventories_source=env["inventories_source"],
		format=env["current_format"],
		start_year=env["eval_start"],
		end_year=env["eval_end"],
		h_start_year=env["hist_start"],
		h_end_year=env["hist_end"],
		eval_iua_column_name=InventoriesColumn.IUA.value,
		hist_iua_column_name=InventoriesColumn.IUA.value,
		exit_year_column_name=InventoriesColumn.ANO_SALIDA_OPERACION.value,
		op_column_name=InventoriesColumn.OPERACION.value
	)
)

EXISTENCIA_HISTORICA_INVA_META = RuleMetadata(
	label="Existencia IUA Remplazado",
	default_col=ValidationColumnNames.IUA_REEMPLAZADO_EXISTENCE.value,
	rule_class=IUAReemplazadoHistoricalExistenceValidation,
	build_params=lambda env: IUAHistoricalExistenceValidationParams(
		inventories_source=env["inventories_source"],
		format=env["current_format"],
		start_year=env["eval_start"],
		end_year=env["eval_end"],
		h_start_year=env["hist_start"],
		h_end_year=env["hist_end"],
		eval_iua_column_name=InventoriesColumn.IUA_REEMPLAZADO.value,
		hist_iua_column_name=InventoriesColumn.IUA.value,
		exit_year_column_name=InventoriesColumn.ANO_SALIDA_OPERACION.value,
		op_column_name=InventoriesColumn.OPERACION.value
	)
)
