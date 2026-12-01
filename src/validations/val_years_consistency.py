from dataclasses import dataclass, field
import pandas as pd
from lib.enums import AssetInventoryType, InventoriesColumn
from lib.functions import get_file_year_index, resolve_column
from src.asset_inventories import AssetInventory

from src.validation_system import (
  BaseValidation,
  ValidationParams, EmptyValidationParams,
  ValidationFailure,
  ValidationType, Severity,
  RuleMetadata
)

@dataclass
class YearsConsistencyValidationParams(ValidationParams):
  """Parámetros para la validación de consistencia cronológica."""
  start_year: int
  end_year: int
  report_type: str | None = None
  years_column_names: list[str | list[str]] = field(
    default_factory=lambda: ['Año', 'Año salida operación']
  )

class YearsConsistencyValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Consistencia de Años',
      v_type=ValidationType.ATOMIC, 
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, YearsConsistencyValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{YearsConsistencyValidationParams.__name__}'")

    # 1. Fallback de seguridad: Si no existe la columna de trazabilidad, saltamos
    if AssetInventory.CUSTOM_YEAR_COLUMN_NAME not in df.columns or df.empty:
      return []

    global_failures = []

    # 2. Evaluación por cada columna candidata
    for candidate in params.years_column_names:
      # Resuelve el nombre real existente en el DataFrame
      col = resolve_column(df, candidate)
      if not col:
        continue

      col_num = pd.to_numeric(df[col], errors='coerce')

      for target_year in range(params.start_year, params.end_year + 1):
        target_index = get_file_year_index(target_year)
        row_mask = df[AssetInventory.CUSTOM_YEAR_COLUMN_NAME] == target_index

        if not row_mask.any():
          continue

        is_bra0 = (params.report_type == AssetInventoryType.BRA0.value) or (target_index == 0 and params.report_type is None)
        is_inva = params.report_type in (
            AssetInventoryType.INVA.value,
            AssetInventoryType.INVTR.value,
        )

        if is_bra0:
          # Para BRA0: Es error si el año es posterior al año de corte base (target_year)
          col_error_mask = row_mask & col_num.notna() & (col_num > target_year)
          error_detail = f"debe ser menor o igual al año base de corte ({target_year})"
        elif is_inva:
          # Para INVA: El año puede ser mayor o igual (nunca menor) al año del reporte o su índice relativo
          is_year_format = col_num >= 1000
          is_valid_year = is_year_format & (col_num >= target_year)
          is_valid_index = (~is_year_format) & (col_num >= target_index)
          is_valid = is_valid_year | is_valid_index

          col_error_mask = row_mask & col_num.notna() & (~is_valid)
          error_detail = f"debe ser mayor o igual al año fiscal ({target_year}) o índice ({target_index}) de la plantilla"
        else:
          # Para BRAFO: Debe coincidir con el año fiscal completo o su índice relativo
          col_error_mask = (
            row_mask & 
            col_num.notna() & 
            (col_num != target_year) & 
            (col_num != target_index)
          )
          error_detail = f"no coincide con el año fiscal ({target_year}) o índice ({target_index}) de la plantilla"

        invalid_indices = df[col_error_mask].index

        for idx in invalid_indices:
          global_failures.append(
            ValidationFailure(
              row_index=idx,
              rule_name=self.name,
              message=f"[{col}] {error_detail}.",
              severity=self.default_severity
            )
          )

    return global_failures


YEARS_CONSISTENCY_META = RuleMetadata(
  label='Consistencia de Años',
  default_col='Consistencia de Años',
  rule_class=YearsConsistencyValidation,
  build_params=lambda env: YearsConsistencyValidationParams(
    start_year=env["eval_start"],
    end_year=env["eval_end"],
    report_type=env.get("report_type"),
    years_column_names=[
      InventoriesColumn.ANO.value,
      InventoriesColumn.ANO_SALIDA_OPERACION.value
      if env.get('report_type') == AssetInventoryType.BRAFO.value 
      else InventoriesColumn.ANO_ENTRADA_OPERACION.value + InventoriesColumn.ANO_REAL_ENTRADA_OPERACION.value
    ]
  )
)
