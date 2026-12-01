from dataclasses import dataclass, field
import pandas as pd
from lib.functions import resolve_all_columns, resolve_column
from lib.enums import InventoriesColumn

from src.validation_system import (
  BaseValidation,
  ValidationParams, EmptyValidationParams,
  ValidationFailure,
  ValidationType, Severity,
  RuleMetadata
)

@dataclass
class AFOConsistencyWithRPPValidationParams(ValidationParams):
  """Parámetros para la validación de consistencia entre RPP y los campos AFO."""
  rpp_col_name: str | list[str] = "RPP"
  afo_cols_names: list[str] = field(default_factory=lambda: [
    'BRAFO', 'BRAFO N4', 'BRAFO N3', 'BRAFO N2',
    'RCBIAFO', 'RCBIAFO N4', 'RCBIAFO N3', 'RCBIAFO N2',
    'RCNAFO', 'RCNAFO N4', 'RCNAFO N3', 'RCNAFO N2',
    'BRAFO TNT', 'RCBIAFO TNT', 'RCNAFO TNT'
  ])


class AFOConsistencyWithRPPValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Consistencia de AFO con RPP',
      v_type=ValidationType.ATOMIC,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, AFOConsistencyWithRPPValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{AFOConsistencyWithRPPValidationParams.__name__}', se recibió {type(params).__name__}")

    rpp_col = resolve_column(df, params.rpp_col_name)
    afo_cols = resolve_all_columns(df, params.afo_cols_names)

    # Si no existe la columna RPP o ninguna columna AFO en el formato, se omite
    if df.empty or not rpp_col or not afo_cols:
      return []

    # 1. Normalización numérica de RPP y de la submatriz AFO
    s_rpp = pd.to_numeric(df[rpp_col], errors='coerce').fillna(-1)
    
    # Rellenamos nulos con 0 para evaluar sumas/distribución numérica
    sub_afo = df[afo_cols].apply(pd.to_numeric, errors='coerce').fillna(0)

    # 2. Máscaras de estado para los campos AFO
    # Condición A: Todos los campos son exactamente 0
    all_zero_mask = (sub_afo == 0).all(axis=1)
    # Condición B: Al menos uno de los campos es diferente de 0
    any_nonzero_mask = (sub_afo != 0).any(axis=1)

    # 3. Detección de infracciones según el valor de RPP
    # Infracción 1: RPP == 1 y NO todos son 0 (hay algún valor != 0)
    err_rpp_1 = (s_rpp == 1) & any_nonzero_mask

    # Infracción 2: RPP == 0 y todos son 0 al mismo tiempo
    err_rpp_0 = (s_rpp == 0) & all_zero_mask

    failures: list[ValidationFailure] = []

    # Fallos para RPP == 1
    for idx in df[err_rpp_1].index:
      failures.append(
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=f"Cuando [{rpp_col}] es 1, todos los campos AFO deben ser 0.",
          severity=self.default_severity
        )
      )

    # Fallos para RPP == 0
    for idx in df[err_rpp_0].index:
      failures.append(
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=f"Cuando [{rpp_col}] es 0, no todos los campos AFO pueden ser 0 simultáneamente.",
          severity=self.default_severity
        )
      )

    return failures


AFO_CONSISTENCY_WITH_RPP_META = RuleMetadata(
  label='Consistencia de AFO con RPP',
  default_col='Consistencia AFO vs RPP',
  rule_class=AFOConsistencyWithRPPValidation,
  build_params=lambda env: AFOConsistencyWithRPPValidationParams(
    rpp_col_name=InventoriesColumn.RPP.value,
    afo_cols_names=
      InventoriesColumn.BRAFO.value + InventoriesColumn.BRAFO_N4.value +
      InventoriesColumn.BRAFO_N3.value + InventoriesColumn.BRAFO_N2.value +
      InventoriesColumn.RCBIAFO.value + InventoriesColumn.RCBIAFO_N4.value +
      InventoriesColumn.RCBIAFO_N3.value + InventoriesColumn.RCBIAFO_N2.value +
      InventoriesColumn.RCNAFO.value + InventoriesColumn.RCNAFO_N4.value +
      InventoriesColumn.RCNAFO_N3.value + InventoriesColumn.RCNAFO_N2.value +
			InventoriesColumn.BRAFO_TNT.value + InventoriesColumn.RCBIAFO_TNT.value +
      InventoriesColumn.RCNAFO_TNT.value
  )
)
