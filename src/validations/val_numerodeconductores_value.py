from dataclasses import dataclass, field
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

@dataclass
class NumeroDeConductoresValueValidationParams(ValidationParams):
	format: Formats
	noconductores_column_name: str | list[str] = field(default_factory=lambda: ['Numero de conductores', 'Cantidad de conductores'])
	activo_column_name: str | list[str] = 'Activo'


class NumeroDeConductoresValueValidation(BaseValidation):
	def __init__(self):
		super().__init__(
			name='Valor Numero de conductores',
			v_type=ValidationType.BUSINESSLOGIC,
			severity=Severity.ERROR
		)

	def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
		if not isinstance(params, NumeroDeConductoresValueValidationParams):
			raise TypeError(f"[{self.name}] Se esperaba '{NumeroDeConductoresValueValidationParams.__name__}', se recibió {type(params).__name__}")

		# 1. Normalizar a lista por si viene un solo string o una lista de alias
		noconductores_col = resolve_column(df, params.noconductores_column_name)
		activo_col = resolve_column(df, params.activo_column_name)

		if df.empty or not noconductores_col:
			return []

		# 3. Conversión segura a numérico
		noconductores_num = pd.to_numeric(df[noconductores_col], errors='coerce')

		# -------------------------------------------------------------------------
		# REGLA ESPECÍFICA (Exclusiva F7 y F12): Excepción por tipo de Activo
		# -------------------------------------------------------------------------
		if activo_col:
			# Sanitización de la columna activo (minúsculas, sin espacios y sin tildes)
			activo_str = df[activo_col].astype(str).str.strip().str.lower()
			activo_str = activo_str.str.replace('ó', 'o', regex=False)
			
			# Máscara lógica: Si es tramos
			is_tramos = activo_str.isin(['tramos'])
			
			# Condición de infracción: Cumple la máscara anterior y la cantidad NO es 1, 2 o 3
			is_invalid_qty = ~noconductores_num.isin([1, 2, 3])
			mask_error = is_tramos & is_invalid_qty
		

		# 4. Extracción de índices fallidos usando la máscara combinada
		invalid_indices = df[mask_error].index

		# 5. Generación de los objetos ValidationFailure
		return [
			ValidationFailure(
				row_index=idx,
				rule_name=self.name,
				message=f"[{noconductores_col}] debe ser 1, 2, o 3 cuando [{activo_col}] = 'Tramos'.",
				severity=self.default_severity
			)
			for idx in invalid_indices
		]

NUMERODECONDUCTORES_VALUE_META = RuleMetadata(
	label='Valor Numero de conductores',
	default_col='Valor Numero de conductores',
	rule_class=NumeroDeConductoresValueValidation,
	build_params=lambda env: NumeroDeConductoresValueValidationParams(
		format=env["current_format"],
		noconductores_column_name=InventoriesColumn.NUMERO_DE_CONDUCTORES.value,
		activo_column_name=InventoriesColumn.ACTIVO.value
	),
	applicable_formats=[Formats.formato7_UC_lineas, Formats.formato12_redes_N1]
)
