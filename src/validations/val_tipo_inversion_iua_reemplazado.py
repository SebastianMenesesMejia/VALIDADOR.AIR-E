from dataclasses import dataclass, field
import pandas as pd
from lib.enums import InventoriesColumn, ValidationColumnNames
from lib.functions import resolve_column
from src.validation_system import (
  BaseValidation,
  ValidationParams, EmptyValidationParams,
  ValidationFailure,
  ValidationType, Severity,
  RuleMetadata
)

EMPTY_VALUES = {'', 'NAN', 'NONE', 'NAT', 'NULL', '-', '.', '<NA>'}

TIPO_CANONICAL_MAP = {
  'I': 'I',
  '1': 'I',
  'II': 'II',
  '2': 'II',
  'III': 'III',
  '3': 'III',
  'IV': 'IV',
  '4': 'IV',
}


@dataclass
class TipoInversionIuaReemplazadoValidationParams(ValidationParams):
  """Parámetros para la validación de coherencia entre Tipo Inversión e IUA reemplazado."""
  tipo_inversion_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.TIPO_INVERSION.value
  )
  iua_reemplazado_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.IUA_REEMPLAZADO.value
  )


class TipoInversionIuaReemplazadoValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Consistencia Tipo Inversión vs IUA Remplazado',
      v_type=ValidationType.BUSINESSLOGIC,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, TipoInversionIuaReemplazadoValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{TipoInversionIuaReemplazadoValidationParams.__name__}', se recibió {type(params).__name__}")

    tipo_col = resolve_column(df, params.tipo_inversion_col_name)
    iua_col = resolve_column(df, params.iua_reemplazado_col_name)

    # Si no existe la columna Tipo Inversión o no existe la columna IUA reemplazado, se omite
    if df.empty or not tipo_col or not iua_col:
      return []

    # 1. Normalización de Tipo Inversión
    s_tipo = df[tipo_col].astype(str).str.strip().str.upper()
    s_tipo = s_tipo.str.replace(r'\.0$', '', regex=True)
    s_tipo_canon = s_tipo.map(TIPO_CANONICAL_MAP)

    # 2. Detección de celdas con IUA reemplazado diligenciado
    s_iua = df[iua_col].astype(str).str.strip().str.upper()
    is_iua_filled = df[iua_col].notna() & ~s_iua.isin(EMPTY_VALUES)

    # 3. Detección de fallos:
    # Regla:
    # - Tipo I y III: Debe tener IUA reemplazado (falla si está vacío)
    # - Tipo II y IV: No debe tener IUA reemplazado (falla si está lleno)
    mask_must_have = s_tipo_canon.isin(['I', 'III'])
    mask_must_not_have = s_tipo_canon.isin(['II', 'IV'])

    err_missing_iua = mask_must_have & (~is_iua_filled)
    err_unexpected_iua = mask_must_not_have & is_iua_filled

    failures: list[ValidationFailure] = []

    # Errores cuando Tipo es I o III y falta IUA reemplazado
    for idx in df[err_missing_iua].index:
      tipo_val = df.loc[idx, tipo_col]
      failures.append(
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=f"Para [{tipo_col}] '{tipo_val}', la columna [{iua_col}] debe estar diligenciada con el IUA reemplazado.",
          severity=self.default_severity
        )
      )

    # Errores cuando Tipo es II o IV y tiene IUA reemplazado diligenciado
    for idx in df[err_unexpected_iua].index:
      tipo_val = df.loc[idx, tipo_col]
      iua_val = df.loc[idx, iua_col]
      failures.append(
        ValidationFailure(
          row_index=idx,
          rule_name=self.name,
          message=f"Para [{tipo_col}] '{tipo_val}', la columna [{iua_col}] debe estar vacía (valor actual: '{iua_val}').",
          severity=self.default_severity
        )
      )

    return failures


TIPO_INVERSION_IUA_REEMPLAZADO_META = RuleMetadata(
  label='Tipo Inversión vs IUA Remplazado',
  default_col=ValidationColumnNames.TIPO_INVERSION_IUA_REEMPLAZADO.value,
  rule_class=TipoInversionIuaReemplazadoValidation,
  build_params=lambda env: TipoInversionIuaReemplazadoValidationParams()
)
