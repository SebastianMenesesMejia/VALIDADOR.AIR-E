from dataclasses import dataclass, field
import pandas as pd

from lib.enums import InventoriesColumn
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
class UCValidaValidationParams(ValidationParams):
  """Parámetros para la validación de existencia de Unidad Constructiva en el catálogo UUCC."""
  uucc_catalog: UUCCCatalog | None = None
  uc_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.UNIDAD_CONSTRUCTIVA.value + InventoriesColumn.UC_ASIMILADA.value
  )
  catalog_uc_candidates: list[str] = field(
    default_factory=lambda: ['UUCC', 'Unidad Constructiva', 'UC']
  )


class UCValidaValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='UC Válida',
      v_type=ValidationType.INTERTABLE,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, UCValidaValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{UCValidaValidationParams.__name__}', se recibió {type(params).__name__}")

    # 1. Comprobación de DataFrame y catálogo
    if df.empty or params.uucc_catalog is None:
      return []

    uc_col = resolve_column(df, params.uc_col_name)
    if not uc_col:
      return []

    s_uc = df[uc_col].astype(str).str.strip().str.upper()
    valid_rows_mask = df[uc_col].notna() & ~s_uc.isin({'', 'NAN', 'NONE', '-', '.', '<NA>'})

    def catalog_unavailable(message: str) -> list[ValidationFailure]:
      return [
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=message,
          severity=Severity.WARNING,
          field_name=uc_col,
          found_value=df.loc[idx, uc_col],
          expected_value="Código de Unidad Constructiva verificable en el catálogo UUCC",
          validation_type=ValidationType.INTERTABLE.name,
        )
        for idx in df[valid_rows_mask].index
      ]

    df_catalog = params.uucc_catalog.get_data()
    if df_catalog.empty:
      return catalog_unavailable(
        "No se pudo verificar la Unidad Constructiva porque el catálogo UUCC "
        "no está disponible o no contiene datos."
      )

    # 2. Resolución de la columna de UC en el catálogo
    cat_uc_col = resolve_column(df_catalog, params.catalog_uc_candidates)
    if not cat_uc_col:
      return catalog_unavailable(
        "No se pudo verificar la Unidad Constructiva porque el catálogo UUCC "
        "no contiene una columna identificadora de UC."
      )

    # 3. Conjunto indexado para búsqueda en O(1)
    valid_uucc_set: set[str] = set(
      df_catalog[cat_uc_col].dropna().astype(str).str.strip().str.upper()
    )

    # 4. Evaluación vectorizada
    # Máscara de fallo: celdas con valor que NO existen en el catálogo maestro
    invalid_mask = valid_rows_mask & (~s_uc.isin(valid_uucc_set))
    invalid_indices = df[invalid_mask].index

    # 5. Construcción de fallos únicamente para las filas infractoras
    return [
      ValidationFailure(
        row_index=idx,
        rule_name=self.name,
        message=f"La [{uc_col}] '{df.loc[idx, uc_col]}' no es una Unidad Constructiva válida según el catálogo maestro de UUCC.",
        severity=self.default_severity
      )
      for idx in invalid_indices
    ]


UC_VALIDA_META = RuleMetadata(
  label='UC Válida',
  default_col='UC Válida',
  rule_class=UCValidaValidation,
  build_params=lambda env: UCValidaValidationParams(
    uucc_catalog=env.get("inventories_source").uucc if env.get("inventories_source") else None
  )
)
