from dataclasses import dataclass, field
import re
from typing import Any
import pandas as pd

from lib.enums import Formats, InventoriesColumn
from lib.functions import resolve_column
from src.validation_system import (
  BaseValidation,
  ValidationParams, EmptyValidationParams,
  ValidationFailure,
  ValidationType, Severity,
  RuleMetadata
)

EMPTY_VALUES = {'', 'NAN', 'NONE', 'NAT', 'NULL', '-', '.', '<NA>'}

def _is_empty(val: Any) -> bool:
  """Determina si un valor se considera vacío o no diligenciado."""
  if val is None or pd.isna(val):
    return True
  return str(val).strip().upper() in EMPTY_VALUES

def _is_filled(val: Any) -> bool:
  return not _is_empty(val)


@dataclass
class RelacionTransformacionConsistencyValidationParams(ValidationParams):
  """
  Parámetros para la validación de coherencia entre [Relación Transformación]
  y las columnas de Capacidad/Potencias, Niveles de Tensión y Factores Secundario/Terciario.
  """
  relacion_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.RELACION_TRANSFORMACION.value
  )
  potencias_cols_names: list[str | list[str]] = field(
    default_factory=lambda: [
      InventoriesColumn.CAPACIDAD.value,
      InventoriesColumn.POTENCIA_BAJA_1.value,
      InventoriesColumn.POTENCIA_BAJA_2.value,
      InventoriesColumn.POTENCIA_BAJA_3.value
    ]
  )
  niveles_cols_names: list[str | list[str]] = field(
    default_factory=lambda: [
      InventoriesColumn.NIVEL_ALTA.value,
      InventoriesColumn.NIVEL_BAJA_1.value,
      InventoriesColumn.NIVEL_BAJA_2.value,
      InventoriesColumn.NIVEL_BAJA_3.value
    ]
  )
  factor_secundario_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.FACTOR_SECUNDARIO.value
  )
  factor_terciario_col_name: str | list[str] = field(
    default_factory=lambda: InventoriesColumn.FACTOR_TERCIARIO.value
  )
  voltage_level_map: dict[float, int] = field(
    default_factory=lambda: {
      220.0: 5,
      110.0: 4,
      34.5: 3,
      13.8: 2
    }
  )


class RelacionTransformacionConsistencyValidation(BaseValidation):
  def __init__(self):
    super().__init__(
      name='Consistencia Relación Transformación',
      v_type=ValidationType.BUSINESSLOGIC,
      severity=Severity.ERROR
    )

  def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
    if not isinstance(params, RelacionTransformacionConsistencyValidationParams):
      raise TypeError(f"[{self.name}] Se esperaba '{RelacionTransformacionConsistencyValidationParams.__name__}', se recibió {type(params).__name__}")

    rel_col = resolve_column(df, params.relacion_col_name)
    if df.empty or not rel_col:
      return []

    # Resolución de columnas de potencias y niveles existentes en el DataFrame
    pot_cols = [resolve_column(df, c) for c in params.potencias_cols_names]
    niv_cols = [resolve_column(df, c) for c in params.niveles_cols_names]
    fact_sec_col = resolve_column(df, params.factor_secundario_col_name)
    fact_ter_col = resolve_column(df, params.factor_terciario_col_name)

    failures: list[ValidationFailure] = []

    for idx in df.index:
      raw_rel = df.loc[idx, rel_col]
      if _is_empty(raw_rel):
        continue

      rel_str = str(raw_rel).strip()
      # Separar por '/'
      parts = [p.strip() for p in rel_str.split('/') if p.strip()]
      if len(parts) < 2:
        failures.append(
          ValidationFailure(
            row_index=idx,
            rule_name=self.name,
            message=f"[{rel_col}]='{rel_str}' debe tener al menos 2 tensiones nominales separadas por '/'.",
            severity=self.default_severity
          )
        )
        continue

      num_windings = len(parts)

      # Extraer valores numéricos de tensión
      voltages: list[float | None] = []
      for p in parts:
        m = re.search(r'(\d+(?:[.,]\d+)?)', p)
        if m:
          try:
            voltages.append(float(m.group(1).replace(',', '.')))
          except ValueError:
            voltages.append(None)
        else:
          voltages.append(None)

      # -----------------------------------------------------------------------
      # Regla 1: Capacidad y Potencias Bajas según número de devanados
      # -----------------------------------------------------------------------
      for i, col in enumerate(pot_cols):
        if not col:
          continue
        val = df.loc[idx, col]
        if i < num_windings:
          # Debe estar diligenciada
          if _is_empty(val):
            failures.append(
              ValidationFailure(
                row_index=idx,
                rule_name=self.name,
                message=f"Para [{rel_col}]='{rel_str}' ({num_windings} devanados), [{col}] es obligatoria.",
                severity=self.default_severity
              )
            )
        else:
          # Devanados excedentes deben estar vacíos
          if _is_filled(val):
            failures.append(
              ValidationFailure(
                row_index=idx,
                rule_name=self.name,
                message=f"[{col}]='{val}' debe estar vacío para [{rel_col}]='{rel_str}' ({num_windings} devanados).",
                severity=self.default_severity
              )
            )

      # -----------------------------------------------------------------------
      # Regla 2: Niveles de Tensión y correspondencia con tensión nominal
      # -----------------------------------------------------------------------
      for i, col in enumerate(niv_cols):
        if not col:
          continue
        val = df.loc[idx, col]
        if i < num_windings:
          # Debe estar diligenciada
          if _is_empty(val):
            failures.append(
              ValidationFailure(
                row_index=idx,
                rule_name=self.name,
                message=f"Para [{rel_col}]='{rel_str}' ({num_windings} devanados), [{col}] es obligatorio.",
                severity=self.default_severity
              )
            )
          else:
            # Validar correspondencia con la tensión nominal
            volt = voltages[i]
            if volt is not None:
              expected_level = params.voltage_level_map.get(volt)
              if expected_level is None:
                expected_level = params.voltage_level_map.get(round(volt, 1))

              if expected_level is not None:
                val_num = pd.to_numeric(val, errors='coerce')
                if pd.isna(val_num) or int(round(val_num)) != expected_level:
                  failures.append(
                    ValidationFailure(
                      row_index=idx,
                      rule_name=self.name,
                      message=f"Para tensión nominal {parts[i]} kV en [{col}], se esperaba nivel {expected_level} (valor actual: '{val}').",
                      severity=self.default_severity
                    )
                  )
        else:
          # Devanados excedentes deben estar vacíos
          if _is_filled(val):
            failures.append(
              ValidationFailure(
                row_index=idx,
                rule_name=self.name,
                message=f"[{col}]='{val}' debe estar vacío para [{rel_col}]='{rel_str}' ({num_windings} devanados).",
                severity=self.default_severity
              )
            )

      # -----------------------------------------------------------------------
      # Regla 3: Factor Secundario y Terciario obligatorios si >= 3 devanados
      # -----------------------------------------------------------------------
      if num_windings >= 3:
        if fact_sec_col and _is_empty(df.loc[idx, fact_sec_col]):
          failures.append(
            ValidationFailure(
              row_index=idx,
              rule_name=self.name,
              message=f"[{fact_sec_col}] es obligatorio cuando [{rel_col}] tiene 3 o más devanados ('{rel_str}').",
              severity=self.default_severity
            )
          )
        if fact_ter_col and _is_empty(df.loc[idx, fact_ter_col]):
          failures.append(
            ValidationFailure(
              row_index=idx,
              rule_name=self.name,
              message=f"[{fact_ter_col}] es obligatorio cuando [{rel_col}] tiene 3 o más devanados ('{rel_str}').",
              severity=self.default_severity
            )
          )

    return failures


RELACION_TRANSFORMACION_CONSISTENCY_META = RuleMetadata(
  label='Consistencia Relación Transformación',
  default_col='Consistencia Relación Transformación',
  rule_class=RelacionTransformacionConsistencyValidation,
  build_params=lambda env: RelacionTransformacionConsistencyValidationParams(),
  applicable_formats=[Formats.formato4_UC_transformadores]
)
