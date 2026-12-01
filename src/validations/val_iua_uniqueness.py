from dataclasses import dataclass, field
import pandas as pd
from src.validation_system import (
	BaseValidation,
	ValidationParams,
	EmptyValidationParams,
	ValidationFailure,
	ValidationType,
	Severity,
	RuleMetadata
)
from lib.enums import Formats, InventoriesColumn, BASE_YEAR, AssetInventoryType
from lib.functions import resolve_column, resolve_all_columns
from src.asset_inventories import AssetInventory, AssetInventoriesCollection

@dataclass
class IUAUniquenessParams(ValidationParams):
	target_col: str | list[str]                   # 'IUA', 'IUA ajustado', etc.
	year_col: str | list[str]                   # 'Año' o 'Año salida operación'
	fu_col: str | list[str] = field(default_factory=lambda: ['FU', 'Fracción costo'])
	activo_col: str | list[str] = 'Activo'
	op_col: str | list[str] = field(default_factory=lambda: ['Operación', 'Operacion'])
	is_cross_year: bool = False       # False = Mismo año (R33), True = Distintos años (R34)
	current_format: Formats = None
	df_reference: pd.DataFrame | None = None  # Pool histórico externo de comparación


class IUAUniquenessValidation(BaseValidation):
	def __init__(self, name: str = "Unicidad IUA", severity: Severity = Severity.ERROR):
		super().__init__(name=name, v_type=ValidationType.BUSINESSLOGIC, severity=severity)

	def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
		if not isinstance(params, IUAUniquenessParams):
			raise TypeError(f"[{self.name}] Se esperaba 'IUAUniquenessParams'")

		target_col = resolve_column(df, params.target_col)
		year_col = resolve_column(df, params.year_col)
		fu_col = resolve_column(df, params.fu_col)
		activo_col = resolve_column(df, params.activo_col)
		op_col = resolve_column(df, params.op_col)

		if df.empty or not target_col or not year_col:
			return []

		# 1. Sanitización de identificadores y omisión estricta de celdas vacías
		s_raw = df[target_col]
		s_id = s_raw.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
		
		is_empty_or_null = (
			s_raw.isna() | 
			s_id.isin(['', 'nan', 'None', 'NAN', '<NA>', 'nat', 'NaT', '-', '.'])
		)
		valid_id_mask = ~is_empty_or_null

		if not valid_id_mask.any():
			return []

		s_year = pd.to_numeric(df[year_col], errors='coerce').fillna(-1).astype(int)
		s_fu = pd.to_numeric(df[fu_col], errors='coerce').fillna(0) if fu_col else pd.Series(0, index=df.index)
		s_activo = df[activo_col].astype(str).str.strip().str.upper() if activo_col else pd.Series("", index=df.index)

		# 1.1 Sanitización de Operación en el DataFrame evaluado
		is_bra0_row = (s_year <= 0) | (s_year == BASE_YEAR)
		if op_col and op_col in df.columns:
			s_op_raw = df[op_col].astype(str).str.strip().str.upper()
			is_op_empty = df[op_col].isna() | s_op_raw.isin(['', 'NAN', 'NONE', '<NA>', 'NAT', '-', '.'])
			s_op = s_op_raw.copy()
			# En BRA0 celdas vacías equivalen a 'S'; en otros a 'N'
			s_op[is_op_empty & is_bra0_row] = 'S'
			s_op[is_op_empty & ~is_bra0_row] = 'N'
		else:
			# Si no existe la columna Operación (ej. BRAFO o tablas sin columna), asumir 'S' para unicidad estricta
			s_op = pd.Series('S', index=df.index)

		# 2. DataFrame evaluado con registros válidos
		df_eval = pd.DataFrame({
			'id': s_id[valid_id_mask],
			'year': s_year[valid_id_mask],
			'fu': s_fu[valid_id_mask],
			'activo': s_activo[valid_id_mask],
			'op': s_op[valid_id_mask],
			'is_eval': True,
			'orig_idx': df[valid_id_mask].index
		})

		# ---------------------------------------------------------------------
		# 3. CONSTRUCCIÓN DEL CONJUNTO DE EVALUACIÓN SEGÚN EL ALCANCE
		# ---------------------------------------------------------------------
		def _build_reference_frame(reference: pd.DataFrame) -> pd.DataFrame:
			"""Normaliza un DataFrame externo para compararlo con las filas evaluadas."""
			if reference is None or reference.empty:
				return pd.DataFrame()

			ref_target_col = resolve_column(reference, params.target_col)
			ref_year_col = resolve_column(reference, params.year_col)
			if not ref_target_col or not ref_year_col:
				return pd.DataFrame()

			ref_fu_col = resolve_column(reference, params.fu_col)
			ref_activo_col = resolve_column(reference, params.activo_col)
			ref_op_col = resolve_column(reference, params.op_col)
			ref_raw = reference[ref_target_col]
			ref_id = ref_raw.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
			eval_ids_set = set(df_eval['id'].unique())

			ref_valid_mask = (
				~ref_raw.isna()
				& ~ref_id.isin(['', 'nan', 'None', 'NAN', '<NA>', 'nat', 'NaT', '-', '.'])
				& ref_id.isin(eval_ids_set)
			)
			if not ref_valid_mask.any():
				return pd.DataFrame()

			ref_s_year = pd.to_numeric(reference[ref_year_col], errors='coerce').fillna(-1).astype(int)
			ref_s_fu = (
				pd.to_numeric(reference[ref_fu_col], errors='coerce').fillna(0)
				if ref_fu_col else pd.Series(0, index=reference.index)
			)
			ref_s_activo = (
				reference[ref_activo_col].astype(str).str.strip().str.upper()
				if ref_activo_col else pd.Series("", index=reference.index)
			)

			ref_is_bra0 = (ref_s_year <= 0) | (ref_s_year == BASE_YEAR)
			if ref_op_col and ref_op_col in reference.columns:
				ref_op_raw = reference[ref_op_col].astype(str).str.strip().str.upper()
				ref_is_op_empty = (
					reference[ref_op_col].isna()
					| ref_op_raw.isin(['', 'NAN', 'NONE', '<NA>', 'NAT', '-', '.'])
				)
				ref_s_op = ref_op_raw.copy()
				ref_s_op[ref_is_op_empty & ref_is_bra0] = 'S'
				ref_s_op[ref_is_op_empty & ~ref_is_bra0] = 'N'
			else:
				ref_s_op = pd.Series('S', index=reference.index)

			return pd.DataFrame({
				'id': ref_id[ref_valid_mask],
				'year': ref_s_year[ref_valid_mask],
				'fu': ref_s_fu[ref_valid_mask],
				'activo': ref_s_activo[ref_valid_mask],
				'op': ref_s_op[ref_valid_mask],
				'is_eval': False,
				'orig_idx': -1,
			})

		if not params.is_cross_year:
			# Regla 33: Duplicados en el mismo año, incluyendo otras fuentes del
			# mismo periodo (por ejemplo INVA e INVTR en la corrida consolidada).
			df_combined = df_eval
			if params.df_reference is not None and not params.df_reference.empty:
				df_ref_valid = _build_reference_frame(params.df_reference)
				if not df_ref_valid.empty:
					df_combined = pd.concat([df_eval, df_ref_valid], ignore_index=True)
			dup_mask = df_combined.duplicated(subset=['id', 'year'], keep=False)
			conflicts_df = df_combined[dup_mask]
			group_keys = ['id', 'year']
		else:
			# Regla 34: Duplicados en distintos años (evaluados + referencia histórica)
			df_combined = df_eval
			if params.df_reference is not None and not params.df_reference.empty:
				df_ref_valid = _build_reference_frame(params.df_reference)
				if not df_ref_valid.empty:
					df_combined = pd.concat([df_eval, df_ref_valid], ignore_index=True)

			# Verificar si el ID existe en 2 o más años diferentes
			years_per_id = df_combined.groupby('id')['year'].transform('nunique')
			cross_dup_mask = years_per_id > 1

			if not cross_dup_mask.any():
				return []

			cross_df = df_combined[cross_dup_mask]

			# -----------------------------------------------------------------
			# REGLA DE EXCEPCIÓN POR OPERACIÓN:
			# Un IUA puede repetirse en años anteriores si en esos años anteriores tuvo Operación = 'N'.
			# Una vez que existió con Operación = 'S', ya no puede repetirse en años posteriores.
			# -----------------------------------------------------------------
			s_entries = cross_df[cross_df['op'] == 'S']
			if s_entries.empty:
				# Si ningún registro tuvo 'S' (todos fueron 'N'), todos los años anteriores fueron 'N' -> Exento
				return []

			min_year_s = s_entries.groupby('id')['year'].min()
			max_year_id = cross_df.groupby('id')['year'].max()

			# IDs infractores: reaparecen en algún año posterior a su primer 'S'
			violating_ids = min_year_s[max_year_id.loc[min_year_s.index] > min_year_s].index
			if violating_ids.empty:
				return []

			# De los IDs infractores, las filas en conflicto son las del primer 'S' y sus reapariciones posteriores
			violating_mask = cross_df['id'].isin(violating_ids)
			violating_df = cross_df[violating_mask]
			row_min_year_s = violating_df['id'].map(min_year_s)
			in_conflict_mask = violating_df['year'] >= row_min_year_s

			conflicts_df = violating_df[in_conflict_mask]
			group_keys = ['id']

		if conflicts_df.empty:
			return []

		# ---------------------------------------------------------------------
		# 4. CONDICIONAMIENTO DE EXCEPCIONES (F7 y FU)
		# ---------------------------------------------------------------------
		is_iua_elemento = target_col.strip().lower() == "iua elemento"
		allows_f7_exemption = True
		allows_fu_exemption = not is_iua_elemento

		f7_exemption = pd.Series(False, index=conflicts_df.index)
		fu_exemption = pd.Series(False, index=conflicts_df.index)

		# Excepción Formato 7: Exactamente 2 registros ('Tramos' y 'Apoyos')
		if allows_f7_exemption:
			is_f7 = params.current_format and Formats.formato7_UC_lineas.name == params.current_format.name
			if is_f7 and activo_col:
				count_group = conflicts_df.groupby(group_keys)['id'].transform('count')
				has_tramos = (conflicts_df['activo'] == 'TRAMOS').groupby([conflicts_df[k] for k in group_keys]).transform('any')
				has_apoyos = (conflicts_df['activo'] == 'APOYOS').groupby([conflicts_df[k] for k in group_keys]).transform('any')
				f7_exemption = (count_group == 2) & has_tramos & has_apoyos

		# Excepción FU: Ningún registro con 100 y suma total <= 100
		if allows_fu_exemption:
			has_any_100 = (
				(conflicts_df['fu'] == 100)
				.groupby([conflicts_df[k] for k in group_keys])
				.transform('any')
				.fillna(False)
				.astype(bool)
			)
			sum_fu = conflicts_df.groupby(group_keys)['fu'].transform('sum').fillna(0)
			fu_exemption = (~has_any_100) & (sum_fu <= 100)

		# ---------------------------------------------------------------------
		# 5. DETERMINACIÓN DE FALLOS
		# ---------------------------------------------------------------------
		failed_conflicts = conflicts_df[(~f7_exemption) & (~fu_exemption)]
		if failed_conflicts.empty:
			return []

		# Filtrar únicamente los fallos que pertenecen a las filas evaluadas (is_eval == True)
		eval_failed = failed_conflicts[failed_conflicts['is_eval']]
		if eval_failed.empty:
			return []

		detail_reason = " sin cumplir excepción de F7" if is_iua_elemento else " sin cumplir excepciones"

		if params.is_cross_year:
			# Extraer todos los años de conflicto por ID (incluyendo tanto evaluados como históricos)
			unique_pairs = failed_conflicts[['id', 'year']].drop_duplicates().sort_values(['id', 'year'])

			years_by_id = {}
			for iua_id, yr in zip(unique_pairs['id'], unique_pairs['year']):
				if yr < 0:
					yr_str = "Sin año"
				elif yr < 1000:
					yr_str = str(BASE_YEAR + yr)
				else:
					yr_str = str(yr)

				if iua_id in years_by_id:
					years_by_id[iua_id].append(yr_str)
				else:
					years_by_id[iua_id] = [yr_str]

			id_to_years_str = {k: ", ".join(v) for k, v in years_by_id.items()}

			return [
				ValidationFailure(
					row_index=int(orig_idx),
					rule_name=self.name,
					message=f"[{target_col}] Se repite en distintos años de reporte ({id_to_years_str.get(row_id, '')}){detail_reason}.",
					severity=self.default_severity
				)
				for orig_idx, row_id in zip(eval_failed['orig_idx'], eval_failed['id'])
			]
		else:
			return [
				ValidationFailure(
					row_index=int(orig_idx),
					rule_name=self.name,
					message=f"[{target_col}] Se repite en el mismo año{detail_reason}.",
					severity=self.default_severity
				)
				for orig_idx in eval_failed['orig_idx']
			]


@dataclass
class IUAUniquenessValidationsParams(ValidationParams):
	"""Parámetros para evaluar múltiples columnas de IUA en ambos alcances temporales."""
	target_cols: list[str]
	year_col: str | list[str]
	current_format: Formats | None = None
	fu_col: str | list[str] = "FU"
	activo_col: str | list[str] = "Activo"
	op_col: str | list[str] = field(default_factory=lambda: ['Operación', 'Operacion'])
	inventories_source: AssetInventoriesCollection | None = None
	target_report_type: str | None = None
	cross_report_reference: pd.DataFrame | None = None
	hist_start_idx: int = 0
	hist_end_idx: int = 5


class IUAUniquenessValidations(BaseValidation):
	def __init__(self, name: str = "Unicidad IUAs", severity: Severity = Severity.ERROR):
		super().__init__(
			name=name,
			v_type=ValidationType.BUSINESSLOGIC,
			severity=severity
		)
		self._validator_engine = IUAUniquenessValidation(name=name, severity=severity)

	def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
		if not isinstance(params, IUAUniquenessValidationsParams):
			raise TypeError(
				f"[{self.name}] Se esperaba '{IUAUniquenessValidationsParams.__name__}', "
				f"se recibió {type(params).__name__}"
			)

		year_col = resolve_column(df, params.year_col)
		fu_col = resolve_column(df, params.fu_col)
		activo_col = resolve_column(df, params.activo_col)
		op_col = resolve_column(df, params.op_col)
		active_target_cols = resolve_all_columns(df, params.target_cols)

		if df.empty or not active_target_cols:
			return []

		# Determinar qué años ya se encuentran en el DataFrame evaluado
		evaluated_years = set()
		if year_col and year_col in df.columns:
			evaluated_years = set(pd.to_numeric(df[year_col], errors='coerce').dropna().astype(int).unique())

		# Construir el pool histórico de referencia a partir de inventories_source
		df_reference = pd.DataFrame()
		if params.inventories_source and params.current_format:
			ref_dfs = []
			src = params.inventories_source

			# Si estamos auditando INVA o BRA0, consultar la base inicial (BRA0) y los inventarios anuales (INVA)
			if params.target_report_type in (
				AssetInventoryType.BRA0.value,
				AssetInventoryType.INVA.value,
				AssetInventoryType.INVTR.value,
				None,
			):
				# 1. BRA0 (año 0)
				for y, inv in src.bra0.items():
					if y not in evaluated_years and (params.hist_start_idx <= y <= params.hist_end_idx):
						d = inv.get_data(params.current_format)
						if not d.empty:
							ref_dfs.append(d)

				# 2. INVA (años 1..N)
				for y, inv in src.inva.items():
					if y not in evaluated_years and (params.hist_start_idx <= y <= params.hist_end_idx):
						d = inv.get_data(params.current_format)
						if not d.empty:
							ref_dfs.append(d)

				# 3. INVTR (años 1..N): evita duplicar IUAs ya ejecutados en otro informe
				for y, inv in getattr(src, "invtr", {}).items():
					if y not in evaluated_years and (params.hist_start_idx <= y <= params.hist_end_idx):
						d = inv.get_data(params.current_format)
						if not d.empty:
							ref_dfs.append(d)

			elif params.target_report_type == AssetInventoryType.BRAFO.value:
				# Para BRAFO, consultar otros años de BRAFO
				for y, inv in src.brafo.items():
					if y not in evaluated_years and (params.hist_start_idx <= y <= params.hist_end_idx):
						d = inv.get_data(params.current_format)
						if not d.empty:
							ref_dfs.append(d)

			if ref_dfs:
				df_reference = pd.concat(ref_dfs, ignore_index=True)

		failures: list[ValidationFailure] = []

		for col in active_target_cols:
			# 1. Regla 33: Mismo año de reporte (df evaluado + otras fuentes del año)
			same_year_params = IUAUniquenessParams(
				target_col=col,
				year_col=year_col,
				fu_col=fu_col,
				activo_col=activo_col,
				op_col=op_col,
				current_format=params.current_format,
				is_cross_year=False,
				df_reference=params.cross_report_reference
			)

			# 2. Regla 34: Años distintos de reporte (df evaluado contra sí mismo y contra el pool histórico)
			distinct_year_params = IUAUniquenessParams(
				target_col=col,
				year_col=year_col,
				fu_col=fu_col,
				activo_col=activo_col,
				op_col=op_col,
				current_format=params.current_format,
				is_cross_year=True,
				df_reference=df_reference
			)

			# Ejecución delegada de ambos scopes
			failures.extend(self._validator_engine.validate(df=df, params=same_year_params))
			failures.extend(self._validator_engine.validate(df=df, params=distinct_year_params))

		return failures


IUA_UNIQUENESS_META = RuleMetadata(
	label="IUA Único",
	default_col="IUA Único",
	rule_class=IUAUniquenessValidations,
	build_params=lambda env: IUAUniquenessValidationsParams(
		target_cols=["IUA", "IUA ajustado", "IUA elemento"],
		year_col=AssetInventory.CUSTOM_YEAR_COLUMN_NAME,
		current_format=env.get("current_format"),
		fu_col=InventoriesColumn.FRACCION_COSTO.value,
		activo_col=InventoriesColumn.ACTIVO.value,
		op_col=InventoriesColumn.OPERACION.value,
		inventories_source=env.get("inventories_source"),
		target_report_type=env.get("report_type"),
		cross_report_reference=env.get("cross_report_reference"),
		hist_start_idx=env.get("hist_start_idx", 0),
		hist_end_idx=env.get("hist_end_idx", 5)
	)
)
