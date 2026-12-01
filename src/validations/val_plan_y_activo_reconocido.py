from dataclasses import dataclass, field
import pandas as pd
from lib.enums import InventoriesColumn
from lib.functions import resolve_column

from src.validation_system import (
  BaseValidation,
  ValidationParams, EmptyValidationParams,
  ValidationFailure,
  ValidationType, Severity,
  RuleMetadata
)

@dataclass
class PlanYActivoReconocidoConsistencyValidationParams(ValidationParams):
  """
  Parámetros para la validación de consistencia de 'Incluido en el plan de inversión aprobado'
  y 'ActivoReconocido' en concordancia con 'Tipo Inventario'.
  """
  tipo_inv_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.TIPO_INVENTARIO.value
  )
  target_cols_names: list[str | list[str]] = field(
    default_factory=lambda: [
      InventoriesColumn.INCLUIDO_EN_EL_PLAN_DE_INVERSION_APROBADO.value,
      InventoriesColumn.ACTIVO_RECONOCIDO.value
    ]
  )


class PlanYActivoReconocidoConsistencyValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Consistencia Plan y Activo Reconocido',
      v_type=ValidationType.BUSINESSLOGIC,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, PlanYActivoReconocidoConsistencyValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{PlanYActivoReconocidoConsistencyValidationParams.__name__}', se recibió {type(params).__name__}")

    tipo_col = resolve_column(df, params.tipo_inv_col_name)

    # Si no existe la columna Tipo Inventario en el DataFrame actual, se omite
    if df.empty or not tipo_col:
      return []

    # 1. Normalización de Tipo Inventario
    tipo_clean = df[tipo_col].astype(str).str.strip().str.upper()
    is_inva = tipo_clean == 'INVA'
    is_invtr = tipo_clean == 'INVTR'

    # Si no hay registros con 'INVA' ni 'INVTR', no aplica la regla
    if not (is_inva | is_invtr).any():
      return []

    failures: list[ValidationFailure] = []

    # 2. Evaluación para cada columna objetivo presente en el DataFrame
    for target_candidate in params.target_cols_names:
      col = resolve_column(df, target_candidate)
      if not col:
        continue

      col_num = pd.to_numeric(df[col], errors='coerce')

      # Infracciones según regla:
      # - Si Tipo Inventario == 'INVA': el valor debe ser 1 (fallo si es != 1 o nulo)
      err_inva = is_inva & (col_num != 1)

      # - Si Tipo Inventario == 'INVTR': el valor debe ser 0 (fallo si es != 0 o nulo)
      err_invtr = is_invtr & (col_num != 0)

      for idx in df[err_inva].index:
        val = df.loc[idx, col]
        failures.append(
          ValidationFailure(
            row_index=idx,
            rule_name=self.name,
            message=f"Cuando [{tipo_col}] es 'INVA', [{col}] debe ser 1 (valor actual: '{val}').",
            severity=self.default_severity
          )
        )

      for idx in df[err_invtr].index:
        val = df.loc[idx, col]
        failures.append(
          ValidationFailure(
            row_index=idx,
            rule_name=self.name,
            message=f"Cuando [{tipo_col}] es 'INVTR', [{col}] debe ser 0 (valor actual: '{val}').",
            severity=self.default_severity
          )
        )

    return failures


PLAN_Y_ACTIVO_RECONOCIDO_META = RuleMetadata(
  label='Consistencia Plan y Activo Reconocido',
  default_col='Consistencia Plan y Activo Reconocido',
  rule_class=PlanYActivoReconocidoConsistencyValidation,
  build_params=lambda env: PlanYActivoReconocidoConsistencyValidationParams()
)
