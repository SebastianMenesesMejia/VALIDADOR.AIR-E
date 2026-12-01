from abc import ABC, abstractmethod
from enum import Enum
from dataclasses import dataclass
import pandas as pd
from typing import Callable, Type, Any
from lib.enums import Formats
import os
from concurrent.futures import ThreadPoolExecutor, as_completed


class ValidationType(Enum):
	ATOMIC = 0
	BUSINESSLOGIC = 1
	INTERTABLE = 2

class Severity(Enum):
	ERROR = "NO CUMPLE"
	WARNING = "REVISAR"

@dataclass
class ValidationFailure:
	"""Representa un error u observación detectada en una fila."""
	row_index: int
	rule_name: str
	message: str
	severity: Severity = Severity.ERROR
	field_name: str = ""
	found_value: Any = None
	expected_value: str = ""
	validation_type: str = ""

@dataclass
class ValidationParams(ABC):
	"""
	Clase base abstracta para los parámetros de configuración de una regla.
	"""
	pass

@dataclass
class EmptyValidationParams(ValidationParams):
	"""Instancia nula por defecto cuando la regla no requiere parámetros."""
	pass

class BaseValidation(ABC):
	"""Clase base abstracta para todas las reglas de validación."""
    
	def __init__(self, name: str, v_type: ValidationType, severity: Severity = Severity.ERROR):
		self.name = name
		self.v_type = v_type
		self.default_severity = severity

	@abstractmethod
	def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
		"""
		Ejecuta la validación y retorna una lista de hallazgos/errores.
		No modifica el DataFrame original directamente.
		"""
		pass

@dataclass
class RuleMetadata:
	"""Contrato estricto para configurar una regla en la UI y en el Hilo."""
	label: str
	default_col: str
	rule_class: Type['BaseValidation']
	build_params: Callable[[dict[str, Any]], 'ValidationParams']
	applicable_formats: list[Formats] = None

class ValidationEngine:
	def __init__(self, df: pd.DataFrame):
		# Garantizamos un RangeIndex plano (0, 1, 2, ...) para alineación exacta de índices
		self.df = df.reset_index(drop=True).copy()
		self.rules: list[tuple[BaseValidation, dict]] = []

	def add_rule(self, rule: BaseValidation, params: dict = None):
		self.rules.append((rule, params or {}))

	@staticmethod
	def _execute_rule(rule: BaseValidation, df: pd.DataFrame, params: dict) -> list[ValidationFailure]:
		"""Método estático aislado para ejecución segura en hilos concurrentes."""
		return rule.validate(df, params)

	def run(self, max_workers: int = None) -> tuple[pd.DataFrame, list[ValidationFailure], pd.DataFrame]:
		all_failures: list[ValidationFailure] = []

		# 1. EJECUCIÓN CONCURRENTE DE REGLAS (Paralelismo por hilos)
		# Si hay 1 sola regla activa, se ejecuta directo sin sobrecarga de hilos
		if len(self.rules) <= 1:
			for rule, params in self.rules:
				failures = self._execute_rule(rule, self.df, params)
				all_failures.extend(failures)
		else:
			# Determinamos el número óptimo de trabajadores sin saturar la CPU
			workers = max_workers or min(len(self.rules), (os.cpu_count() or 4))
			
			with ThreadPoolExecutor(max_workers=workers) as executor:
				# Despachamos todas las reglas simultáneamente
				future_to_rule = {
					executor.submit(self._execute_rule, rule, self.df, params): rule
					for rule, params in self.rules
				}
				
				for future in as_completed(future_to_rule):
					try:
						failures = future.result()
						all_failures.extend(failures)
					except Exception as exc:
						rule_failed = future_to_rule[future]
						print(f"Error ejecutando la regla [{rule_failed.name}]: {exc}")
						raise exc

		# 2. Construir la columna de estado y detalle en el DataFrame principal
		self.df['ESTADO_VALIDACION'] = 'CUMPLE'
		self.df['DETALLE_ERRORES'] = ''

		for failure in all_failures:
			idx = failure.row_index
			
			# Actualizar estado (ERROR tiene prioridad sobre WARNING)
			if failure.severity == Severity.ERROR or self.df.loc[idx, 'ESTADO_VALIDACION'] == 'CUMPLE':
				self.df.loc[idx, 'ESTADO_VALIDACION'] = failure.severity.value

			# Concatenar el mensaje de error
			prev = self.df.loc[idx, 'DETALLE_ERRORES']
			msg = f"{failure.message}"
			self.df.loc[idx, 'DETALLE_ERRORES'] = f"{prev};\n {msg}" if prev else msg

		# 3. Crear el DataFrame del reporte detallado (para la pestaña de auditoría)
		df_reporte = pd.DataFrame([
			{
				"Fila": f.row_index + 2,  # +2 para coincidir con el número de fila en Excel
				"Regla": f.rule_name,
				"Severidad": f.severity.value,
				"Detalle": f.message
			}
			for f in all_failures
		])

		return self.df, all_failures, df_reporte

# class ValidationEngine:
# 	def __init__(self, df: pd.DataFrame):
# 		self.df = df.copy()
# 		self.rules: list[tuple[BaseValidation, dict]] = []

# 	def add_rule(self, rule: BaseValidation, params: dict = None):
# 		self.rules.append((rule, params or {}))

# 	def run(self) -> tuple[pd.DataFrame, list[ValidationFailure], pd.DataFrame]:
# 		all_failures: list[ValidationFailure] = []

# 		# 1. Ejecutar cada regla
# 		for rule, params in self.rules:
# 			failures = rule.validate(self.df, params)
# 			all_failures.extend(failures)

# 		# 2. Construir la columna de estado y detalle en el DataFrame principal
# 		self.df['ESTADO_VALIDACION'] = 'CUMPLE'
# 		self.df['DETALLE_ERRORES'] = ''

# 		for failure in all_failures:
# 			idx = failure.row_index
			
# 			# Actualizar estado (ERROR tiene prioridad sobre WARNING)
# 			if failure.severity == Severity.ERROR or self.df.loc[idx, 'ESTADO_VALIDACION'] == 'CUMPLE':
# 				self.df.loc[idx, 'ESTADO_VALIDACION'] = failure.severity.value

# 			# Concatenar el mensaje de error
# 			prev = self.df.loc[idx, 'DETALLE_ERRORES']
# 			msg = f"[{failure.rule_name}]"
# 			self.df.loc[idx, 'DETALLE_ERRORES'] = f"{prev}; {msg}" if prev else msg

# 		# 3. Crear el DataFrame del reporte detallado (para la pestaña de auditoría)
# 		df_reporte = pd.DataFrame([
# 			{
# 				"Fila": f.row_index + 2,  # +2 para coincidir con el número de fila en Excel
# 				"Regla": f.rule_name,
# 				"Severidad": f.severity.value,
# 				"Detalle": f.message
# 			}
# 			for f in all_failures
# 		])

# 		return self.df, all_failures, df_reporte
