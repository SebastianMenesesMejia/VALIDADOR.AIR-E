from dataclasses import dataclass, field
import pandas as pd

from lib.enums import InventoriesColumn, Formats
from lib.functions import resolve_column
from src.asset_inventories import UUCCCatalog
from src.validation_system import (
  BaseValidation,
  ValidationParams, EmptyValidationParams,
  ValidationFailure,
  ValidationType, Severity,
  RuleMetadata
)

@dataclass
class AreaReconocidaCorrespondenceValidationParams(ValidationParams):
  """Parámetros para la validación de correspondencia de AreaReconocida contra el catálogo UUCC."""
  uucc_catalog: UUCCCatalog | None = None
  area_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.AREA_RECONOCIDA.value
  )
  uc_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.UNIDAD_CONSTRUCTIVA.value + InventoriesColumn.UC_ASIMILADA.value
  )
  catalog_uc_candidates: list[str] = field(
    default_factory=lambda: ['UUCC', 'Unidad Constructiva', 'UC']
  )
  catalog_area_candidates: list[str] = field(
    default_factory=lambda: [
      'Área (m2) reconocida', 'Area (m2) reconocida', 
      'Área reconocida (m2)', 'Area reconocida (m2)',
      'Área reconocida', 'Area reconocida'
    ]
  )


class AreaReconocidaCorrespondenceValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Correspondencia AreaReconocida',
      v_type=ValidationType.INTERTABLE,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, AreaReconocidaCorrespondenceValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{AreaReconocidaCorrespondenceValidationParams.__name__}', se recibió {type(params).__name__}")

    # 1. Comprobación de DataFrame y catálogo
    if df.empty or params.uucc_catalog is None:
      return []

    area_col = resolve_column(df, params.area_col_name)
    uc_col = resolve_column(df, params.uc_col_name)

    # Si el formato no cuenta con AreaReconocida o Unidad Constructiva, se omite limpiamente
    if not area_col or not uc_col:
      return []

    s_uc = df[uc_col].astype(str).str.strip().str.upper()
    has_uc_mask = df[uc_col].notna() & ~s_uc.isin({'', 'NAN', 'NONE', '-', '.', '<NA>'})

    def catalog_unavailable(message: str) -> list[ValidationFailure]:
      return [
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=message,
          severity=Severity.WARNING,
          field_name=area_col,
          found_value=df.loc[idx, area_col],
          expected_value="Área reconocida verificable en el catálogo UUCC",
          validation_type=ValidationType.INTERTABLE.name,
        )
        for idx in df[has_uc_mask].index
      ]

    df_catalog = params.uucc_catalog.get_data()
    if df_catalog.empty:
      return catalog_unavailable(
        "No se pudo verificar el Área reconocida porque el catálogo UUCC "
        "no está disponible o no contiene datos."
      )

    # 2. Resolución de columnas en el catálogo maestro UUCC
    cat_uc_col = resolve_column(df_catalog, params.catalog_uc_candidates)
    cat_area_col = resolve_column(df_catalog, params.catalog_area_candidates)

    if not cat_uc_col or not cat_area_col:
      return catalog_unavailable(
        "No se pudo verificar el Área reconocida porque faltan las columnas "
        "de UC o área en el catálogo UUCC."
      )

    # 3. Construcción del diccionario de búsqueda rápida O(1)
    catalog_clean_uc = df_catalog[cat_uc_col].astype(str).str.strip().str.upper()
    catalog_area_map: dict[str, str] = dict(zip(catalog_clean_uc, df_catalog[cat_area_col].astype(str).str.strip()))

    # 4. Normalización y filtrado vectorial de la columna Unidad Constructiva
    if not has_uc_mask.any():
      return []

    # 5. Mapeo vectorial de áreas esperadas según la UC
    expected_areas = s_uc.map(catalog_area_map)

    # Caso 1: La UC no se encuentra en el archivo maestro de UUCC
    not_found_mask = has_uc_mask & expected_areas.isna()

    # Caso 2: La UC sí existe en el maestro, evaluamos discrepancia de área
    found_mask = has_uc_mask & expected_areas.notna()

    # Conversión numérica vectorial con soporte para coma o punto decimal
    s_actual_num = pd.to_numeric(
      df[area_col].astype(str).str.replace(',', '.', regex=False).str.strip(),
      errors='coerce'
    )
    s_expected_num = pd.to_numeric(
      expected_areas.astype(str).str.replace(',', '.', regex=False).str.strip(),
      errors='coerce'
    )

    # Infracción numérica: se evalúa únicamente cuando ambos valores son numéricos.
    # Los valores no numéricos (ej. 'PDTE', textos o vacíos) se ignoran intencionalmente.
    both_numeric = s_actual_num.notna() & s_expected_num.notna()
    num_mismatch = both_numeric & ((s_actual_num - s_expected_num).abs() >= 1e-4)

    area_mismatch_mask = found_mask & num_mismatch

    failures: list[ValidationFailure] = []

    # Generación de fallos para Caso 1 (UC no encontrada)
    for idx in df[not_found_mask].index:
      failures.append(
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=f"La [{uc_col}] '{df.loc[idx, uc_col]}' no fue encontrada en el archivo maestro de UUCC.",
          severity=self.default_severity
        )
      )

    # Generación de fallos para Caso 2 (Área no coincide)
    for idx in df[area_mismatch_mask].index:
      failures.append(
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=f"[{area_col}]='{df.loc[idx, area_col]}' no corresponde al área reconocida en el archivo UUCC para la UC '{df.loc[idx, uc_col]}' (esperado: '{expected_areas.loc[idx]}').",
          severity=self.default_severity
        )
      )

    return failures


AREA_RECONOCIDA_CORRESPONDENCE_META = RuleMetadata(
  label='Correspondencia AreaReconocida',
  default_col='Correspondencia AreaReconocida',
  rule_class=AreaReconocidaCorrespondenceValidation,
  build_params=lambda env: AreaReconocidaCorrespondenceValidationParams(
    uucc_catalog=env.get("inventories_source").uucc if env.get("inventories_source") else None
  ),
	applicable_formats=[Formats.formato4_UC_transformadores, Formats.formato6_UC_SE]
)
