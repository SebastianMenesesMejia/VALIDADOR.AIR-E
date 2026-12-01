from dataclasses import dataclass, field
import pandas as pd

from lib.enums import Formats, InventoriesColumn, ValidationColumnNames
from lib.functions import resolve_column
from src.asset_inventories import UUCCCatalog
from src.validation_system import (
  BaseValidation,
  ValidationParams, EmptyValidationParams,
  ValidationFailure,
  ValidationType, Severity,
  RuleMetadata
)

EMPTY_VALUES = {'', 'NAN', 'NONE', 'NAT', 'NULL', '-', '.', '<NA>'}


def _is_filled_series(series: pd.Series) -> pd.Series:
  """Determina de forma vectorizada si las celdas contienen un valor no vacío."""
  s_clean = series.astype(str).str.strip().str.upper()
  return series.notna() & ~s_clean.isin(EMPTY_VALUES)


def _normalize_text_series(series: pd.Series) -> pd.Series:
  """Normaliza texto eliminando tildes, pasando a mayúsculas y quitando espacios extras."""
  s = series.astype(str).str.strip().str.upper()
  replacements = {'Á': 'A', 'É': 'E', 'Í': 'I', 'Ó': 'O', 'Ú': 'U', 'Ü': 'U'}
  for orig, repl in replacements.items():
    s = s.str.replace(orig, repl, regex=False)
  return s


@dataclass
class BahiaLineaTransformadorConsistencyValidationParams(ValidationParams):
  """
  Parámetros para la validación de coherencia en Formato 6:
  - [IUL Línea] debe estar lleno si [Descripción UC] contiene 'BAHÍA DE LÍNEA'.
  - [IUA Transformador] debe estar lleno si [Descripción UC] contiene 'BAHÍA DE TRANSFORMADOR'.
  """
  uucc_catalog: UUCCCatalog | None = None
  descripcion_uc_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.DESCRIPCION_UC.value
  )
  iul_linea_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.IUL_LINEA.value
  )
  iua_transformador_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.IUA_TRANSFORMADOR.value
  )
  uc_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.UNIDAD_CONSTRUCTIVA.value + InventoriesColumn.UC_ASIMILADA.value
  )
  catalog_uc_candidates: list[str] = field(
    default_factory=lambda: ['UUCC', 'Unidad Constructiva', 'UC']
  )
  catalog_desc_candidates: list[str] = field(
    default_factory=lambda: [
      'Descripción UC', 'Descripcion UC', 'Descripción', 'Descripcion',
      'DESCRIPCIÓN', 'DESCRIPCION', 'Descripción de la UC'
    ]
  )


class BahiaLineaTransformadorConsistencyValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Consistencia Bahías F6',
      v_type=ValidationType.BUSINESSLOGIC,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, BahiaLineaTransformadorConsistencyValidationParams):
      raise TypeError(
        f"[{self.name}] Se esperaba '{BahiaLineaTransformadorConsistencyValidationParams.__name__}', "
        f"se recibió {type(params).__name__}"
      )

    if df.empty:
      return []

    # 1. Obtención de la descripción de la UC (directa de la hoja o mapeada desde el catálogo UUCC)
    desc_col = resolve_column(df, params.descripcion_uc_col_name)

    if desc_col:
      s_desc = df[desc_col]
      desc_display_col = desc_col
    elif params.uucc_catalog is not None:
      uc_col = resolve_column(df, params.uc_col_name)
      df_catalog = params.uucc_catalog.get_data() if uc_col else pd.DataFrame()
      if not df_catalog.empty:
        cat_uc_col = resolve_column(df_catalog, params.catalog_uc_candidates)
        cat_desc_col = resolve_column(df_catalog, params.catalog_desc_candidates)
        if cat_uc_col and cat_desc_col:
          clean_cat_uc = df_catalog[cat_uc_col].astype(str).str.strip().str.upper()
          desc_map = dict(zip(clean_cat_uc, df_catalog[cat_desc_col].astype(str).str.strip()))
          s_uc = df[uc_col].astype(str).str.strip().str.upper()
          s_desc = s_uc.map(desc_map).fillna('')
          desc_display_col = 'Descripción UC'
        else:
          return []
      else:
        return []
    else:
      return []

    # 2. Normalización de descripciones y detección de patrones
    s_desc_norm = _normalize_text_series(s_desc)
    is_bahia_linea = s_desc_norm.str.contains('BAHIA DE LINEA', regex=False, na=False)
    is_bahia_trafo = s_desc_norm.str.contains('BAHIA DE TRANSFORMADOR', regex=False, na=False)

    if not is_bahia_linea.any() and not is_bahia_trafo.any():
      return []

    # 3. Resolución y comprobación de IUL Línea
    iul_col = resolve_column(df, params.iul_linea_col_name)
    if iul_col:
      iul_filled = _is_filled_series(df[iul_col])
      iul_display = iul_col
    else:
      iul_filled = pd.Series(False, index=df.index)
      iul_display = params.iul_linea_col_name[0] if isinstance(params.iul_linea_col_name, list) else params.iul_linea_col_name

    err_linea = is_bahia_linea & (~iul_filled)

    # 4. Resolución y comprobación de IUA Transformador
    trafo_col = resolve_column(df, params.iua_transformador_col_name)
    if trafo_col:
      trafo_filled = _is_filled_series(df[trafo_col])
      trafo_display = trafo_col
    else:
      trafo_filled = pd.Series(False, index=df.index)
      trafo_display = params.iua_transformador_col_name[0] if isinstance(params.iua_transformador_col_name, list) else params.iua_transformador_col_name

    err_trafo = is_bahia_trafo & (~trafo_filled)

    # 5. Generación de fallos
    failures: list[ValidationFailure] = []

    for idx in df[err_linea].index:
      desc_val = s_desc.loc[idx]
      failures.append(
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=(
            f"Cuando [{desc_display_col}] contiene 'BAHÍA DE LÍNEA' (valor: '{desc_val}'), "
            f"la columna [{iul_display}] debe estar diligenciada."
          ),
          severity=self.default_severity
        )
      )

    for idx in df[err_trafo].index:
      desc_val = s_desc.loc[idx]
      failures.append(
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=(
            f"Cuando [{desc_display_col}] contiene 'BAHÍA DE TRANSFORMADOR' (valor: '{desc_val}'), "
            f"la columna [{trafo_display}] debe estar diligenciada."
          ),
          severity=self.default_severity
        )
      )

    return failures


BAHIA_LINEA_TRANSFORMADOR_CONSISTENCY_META = RuleMetadata(
  label='Consistencia Bahías F6',
  default_col=ValidationColumnNames.BAHIA_LINEA_TRANSFORMADOR_CONSISTENCY.value,
  rule_class=BahiaLineaTransformadorConsistencyValidation,
  build_params=lambda env: BahiaLineaTransformadorConsistencyValidationParams(
    uucc_catalog=env.get("inventories_source").uucc if env.get("inventories_source") else None
  ),
  applicable_formats=[Formats.formato6_UC_SE]
)
