"""
Módulo conservado para compatibilidad retroactiva.
La lógica ha sido ampliada y trasladada a `val_plan_y_activo_reconocido.py`.
"""
from src.validations.val_plan_y_activo_reconocido import (
  PlanYActivoReconocidoConsistencyValidation as PlanInversionAprobadoValidation,
  PlanYActivoReconocidoConsistencyValidationParams as PlanInversionAprobadoValidationParams,
  PLAN_Y_ACTIVO_RECONOCIDO_META as PLAN_INVERSION_APROBADO_META,
  PlanYActivoReconocidoConsistencyValidation,
  PlanYActivoReconocidoConsistencyValidationParams,
  PLAN_Y_ACTIVO_RECONOCIDO_META
)

__all__ = [
  'PlanInversionAprobadoValidation',
  'PlanInversionAprobadoValidationParams',
  'PLAN_INVERSION_APROBADO_META',
  'PlanYActivoReconocidoConsistencyValidation',
  'PlanYActivoReconocidoConsistencyValidationParams',
  'PLAN_Y_ACTIVO_RECONOCIDO_META'
]

