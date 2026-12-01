from dataclasses import dataclass, field
from lib.enums import Formats, InventoriesColumn
from lib.functions import resolve_column
import pandas as pd
import unicodedata

from src.validation_system import (
  BaseValidation,
  ValidationParams, EmptyValidationParams,
  ValidationFailure,
  ValidationType, Severity,
  RuleMetadata
)

@dataclass
class CantidadValueValidationParams(ValidationParams):
  """
  Parámetros de configuración para la validación de la columna Cantidad.
  """
  format: Formats
  cantidad_column_name: str | list[str] = 'Cantidad'
  activo_column_name: str | list[str] = 'Activo'
  operacion_column_name: str | list[str] = field(
    default_factory=lambda: ['Operación', 'Operacion']
  )
  

class CantidadValueValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Valor Cantidad',
      v_type=ValidationType.ATOMIC,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    """
    Ejecuta la validación vectorizada de las reglas de negocio para la columna Cantidad.
    - F7, F8, F12 (Operación == 'S' y Activo != Tramos/Canalización): Cantidad == 1.
    """
    if not isinstance(params, CantidadValueValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{CantidadValueValidationParams.__name__}', se recibió {type(params).__name__}") 

    cantidad_col = resolve_column(df, params.cantidad_column_name)
    activo_col = resolve_column(df, params.activo_column_name)
    op_col = resolve_column(df, params.operacion_column_name)

    # 1. Si alguna de las columnas requeridas no existe, saltamos la validación
    if df.empty or not cantidad_col or not activo_col or not op_col:
      return []

    # 2. Conversión segura a numérico (los valores vacíos o texto corrupto serán NaN)
    cantidad_num = pd.to_numeric(df[cantidad_col], errors='coerce')

    # 3. Sanitización de la columna activo (minúsculas, sin espacios y sin tildes)
    activo_str = df[activo_col].astype(str).str.strip().str.lower()

    # Elimina todas las tildes de forma genérica
    activo_str = (
      activo_str.str.normalize("NFKD")
      .str.encode("ascii", errors="ignore")
      .str.decode("utf-8")
    )

    # 4. Máscara lógica: Si NO contiene las cadenas 'tramos' ni 'canalizacion'
    # El patrón regex queda como: 'tramos|canalizacion'
    patron = "tramos|canalizacion"
    is_not_tramos_canalizacion = ~activo_str.str.contains(patron, na=False, regex=True)

    # 5. Máscara lógica: Operación es 'S'
    op_clean = df[op_col].astype(str).str.strip().str.upper()
    is_operacion_s = op_clean == 'S'
		
    # Condición de infracción: Operación es 'S', no es Tramos/Canalización y la cantidad NO es 1
    mask_error = is_operacion_s & is_not_tramos_canalizacion & (cantidad_num != 1)

    # 6. Extracción de índices fallidos usando la máscara combinada
    invalid_indices = df[mask_error].index

    # 7. Generación de los objetos ValidationFailure
    return [
      ValidationFailure(
        row_index=idx,
        rule_name=self.name,
        message=f"[{cantidad_col}] Debe ser 1 si [{activo_col}] no es Tramos o Canalización y [{op_col}] es 'S'.",
        severity=self.default_severity
      )
      for idx in invalid_indices
    ]

CANTIDAD_VALUE_META = RuleMetadata(
  label='Valor Cantidad',
  default_col='Valor Cantidad',
  rule_class=CantidadValueValidation,
  build_params=lambda env: CantidadValueValidationParams(
    # Inyectamos el formato dinámicamente desde el worker
    format=env["current_format"],
    cantidad_column_name=InventoriesColumn.CANTIDAD.value,
    activo_column_name=InventoriesColumn.ACTIVO.value,
    operacion_column_name=InventoriesColumn.OPERACION.value
  ),
  applicable_formats=[Formats.formato7_UC_lineas, Formats.formato8_UC_eq_linea, Formats.formato12_redes_N1]
)
