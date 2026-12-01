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
class EntradaRealOperacionConsistencyValidationParams(ValidationParams):
  """Parámetros para la validación de consistencia entre Operación y fechas reales de entrada."""
  operacion_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.OPERACION.value
  )
  mes_real_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.MES_REAL_ENTRADA_OPERACION.value
  )
  ano_real_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.ANO_REAL_ENTRADA_OPERACION.value
  )
	



class EntradaRealOperacionConsistencyValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Consistencia Entrada en Operación',
      v_type=ValidationType.ATOMIC,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, EntradaRealOperacionConsistencyValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{EntradaRealOperacionConsistencyValidationParams.__name__}', se recibió {type(params).__name__}")

    op_col = resolve_column(df, params.operacion_col_name)
    mes_col = resolve_column(df, params.mes_real_col_name)
    ano_col = resolve_column(df, params.ano_real_col_name)

    # Si no existe la columna de Operación o ninguna de las columnas de fechas reales, omitimos
    if df.empty or not op_col or (not mes_col and not ano_col):
      return []

    # Helper para determinar si una celda contiene un valor no vacío
    def _is_filled(series: pd.Series) -> pd.Series:
      s_str = series.astype(str).str.strip()
      return series.notna() & ~s_str.isin(['', 'nan', 'None', 'NAN', 'NaN', '-', 'nat', 'NaT'])

    # 1. Normalización de Operación y máscara cuando NO es 'S'
    op_clean = df[op_col].astype(str).str.strip().str.upper()
    op_is_not_s = op_clean != 'S'

    # 2. Detección de celdas diligenciadas en mes y año real
    mes_filled = _is_filled(df[mes_col]) if mes_col else pd.Series(False, index=df.index)
    ano_filled = _is_filled(df[ano_col]) if ano_col else pd.Series(False, index=df.index)

    # 3. Detección de error: Operación != 'S' y alguno de los dos campos está diligenciado
    error_mask = op_is_not_s & (mes_filled | ano_filled)

    invalid_indices = df[error_mask].index
    failures: list[ValidationFailure] = []

    for idx in invalid_indices:
      invalid_fields = []
      if mes_col and mes_filled.loc[idx]:
        invalid_fields.append(f"[{mes_col}]='{df.loc[idx, mes_col]}'")
      if ano_col and ano_filled.loc[idx]:
        invalid_fields.append(f"[{ano_col}]='{df.loc[idx, ano_col]}'")

      detail = ", ".join(invalid_fields)
      op_val = df.loc[idx, op_col]
      failures.append(

        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=f"Cuando [{op_col}] no es 'S' (valor: '{op_val}'), el mes y año real de entrada deben estar vacíos ({detail}).",
          severity=self.default_severity
        )
      )
    return failures



ENTRADA_REAL_OPERACION_CONSISTENCY_META = RuleMetadata(
  label='Consistencia Entrada Real en Operación',
  default_col='Consistencia Entrada Real en Operación',
  rule_class=EntradaRealOperacionConsistencyValidation,
  build_params=lambda env: EntradaRealOperacionConsistencyValidationParams()
)

