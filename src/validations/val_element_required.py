from dataclasses import dataclass, field
import pandas as pd
from lib.enums import Formats, InventoriesColumn
from lib.functions import resolve_all_columns, resolve_column

from src.validation_system import (
  BaseValidation,
  ValidationParams, EmptyValidationParams,
  ValidationFailure,
  ValidationType, Severity,
  RuleMetadata
)

@dataclass
class ElementRequiredValidationParams(ValidationParams):
  element_cols_names: str | list[str]
  fu_col_name: str | list[str] = field(default_factory=lambda: ['FU', 'Fracción costo'])


class ElementRequiredValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Elemento Requerido',
      v_type=ValidationType.BUSINESSLOGIC,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, ElementRequiredValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{ElementRequiredValidationParams.__name__}', se recibió {type(params).__name__}")

    element_cols = resolve_all_columns(df, params.element_cols_names)
    fu_col = resolve_column(df, params.fu_col_name)

    if df.empty or not element_cols or not fu_col:
      return []

    # 1. Conversión de FU a numérico (valores corruptos/vacíos serán tratados de forma segura)
    s_fu = pd.to_numeric(df[fu_col], errors='coerce').fillna(0)
    
    # Condición de activación: FU < 100
    fu_lt_100_mask = s_fu < 100

    if not fu_lt_100_mask.any():
      return []

    # 2. Evaluación vectorizada por cada columna de elemento encontrada
    failures = []
    empty_strings = ['', 'nan', 'None', 'NAN', '<NA>', 'nat', 'NaT', '-', '.']

    for col in element_cols:
      s_raw = df[col]
      s_clean = s_raw.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
      
      # Detectar si la celda está vacía o nula
      is_empty_mask = s_raw.isna() | s_clean.isin(empty_strings)

      # Infracción: Requiere elemento (FU < 100) y la celda está vacía
      error_mask = fu_lt_100_mask & is_empty_mask
      invalid_indices = df[error_mask].index

      for idx in invalid_indices:
        fu_val = s_fu.loc[idx]
        failures.append(
          ValidationFailure(
            row_index=idx,
            rule_name=self.name,
            message=f"[{col}] es obligatorio cuando [{fu_col}] es menor a 100 (FU actual: {fu_val}).",
            severity=self.default_severity
          )
        )

    return failures


ELEMENT_REQUIRED_META = RuleMetadata(
  label='Elemento Requerido',
  default_col='Elemento Requerido',
  rule_class=ElementRequiredValidation,
  build_params=lambda env: ElementRequiredValidationParams(
    element_cols_names=InventoriesColumn.CODIGO_ELEMENTO.value + InventoriesColumn.IUA_ELEMENTO.value,
    fu_col_name=InventoriesColumn.FRACCION_COSTO.value
  ),
  applicable_formats=[Formats.formato6_UC_SE, Formats.formato10_CC]
)
