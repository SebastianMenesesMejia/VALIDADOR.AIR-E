from dataclasses import dataclass, field
from typing import Any, Callable
import pandas as pd
from src.validation_system import (
	BaseValidation,
	ValidationParams,
	EmptyValidationParams,
	ValidationFailure,
	ValidationType,
	Severity
)

# Tipo comodín: acepta el valor puro T o la tupla (T, Severity)
ConstraintVal = Any | tuple[Any, Severity]

@dataclass
class ColumnConstraint:
	"""Define las restricciones atómicas sobre una columna específica."""
	col_name: str
	required: bool | tuple[bool, Severity] = False
	must_be_empty: bool | tuple[bool, Severity] = False
	is_integer: bool | tuple[bool, Severity] = False
	min_len: int | tuple[int, Severity] | None = None
	max_len: int | tuple[int, Severity] | None = None
	exact_len: int | tuple[int, Severity] | None = None
	min_val: float | tuple[float, Severity] | None = None
	max_val: float | tuple[float, Severity] | None = None
	allowed_values: list[Any] | tuple[list[Any], Severity] | None = None
	regex: str | tuple[str, Severity] | None = None
	custom_predicate: Callable[[pd.Series], pd.Series] | tuple[Callable[[pd.Series], pd.Series], Severity] | None = None
	error_msg: str = "Valor inválido"
	default_severity: Severity = Severity.ERROR

	def resolve(self, constraint_attr: ConstraintVal) -> tuple[Any, Severity]:
		"""Desempaqueta (valor, severidad). Si no viene tupla, usa default_severity."""
		if isinstance(constraint_attr, tuple) and len(constraint_attr) == 2 and isinstance(constraint_attr[1], Severity):
			return constraint_attr[0], constraint_attr[1]
		return constraint_attr, self.default_severity

@dataclass
class SchemaValidationParams(ValidationParams):
	constraints: list[ColumnConstraint] = field(default_factory=list)

class SchemaValidation(BaseValidation):
	def __init__(self, name: str = "Validación de Esquema", severity: Severity = Severity.ERROR):
		super().__init__(name=name, v_type=ValidationType.ATOMIC, severity=severity)

	def validate(self, df: pd.DataFrame, params: ValidationParams = EmptyValidationParams()) -> list[ValidationFailure]:
		if not isinstance(params, SchemaValidationParams):
			raise TypeError(f"[{self.name}] Se esperaba '{SchemaValidationParams.__name__}'")

		if df.empty:
			return []

		failures: list[ValidationFailure] = []

		for c in params.constraints:
			if c.col_name not in df.columns:
				continue

			s_raw = df[c.col_name]
			
			# Detección limpia de nulos o strings vacíos sin contaminar los textos
			is_null_mask = s_raw.isna() | (s_raw.astype(str).str.strip().isin(['', 'nan', 'None', 'NAN', '-']))
			valid_values_mask = ~is_null_mask

			# Series formateadas para comparaciones seguras
			s_str = s_raw.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
			s_num = pd.to_numeric(s_raw, errors='coerce')

			# 1. No Nulos / Requerido
			req_val, req_sev = c.resolve(c.required)
			if req_val:
				for idx in df[is_null_mask].index:
					failures.append(ValidationFailure(idx, self.name, f"[{c.col_name}] El campo es obligatorio.", req_sev))

			# 1.1. Debe estar vacío (NUEVO)
			empty_val, empty_sev = c.resolve(c.must_be_empty)
			if empty_val:
				# Si hay valores válidos (no nulos), es un fallo
				for idx in df[valid_values_mask].index:
					failures.append(ValidationFailure(
						idx, 
						self.name, 
						f"[{c.col_name}] El campo debe estar vacío.", 
						empty_sev
					))

			# 2. Longitud Exacta
			exact_len_val, exact_len_sev = c.resolve(c.exact_len)
			if exact_len_val is not None:
				len_mask = valid_values_mask & (s_str.str.len() != exact_len_val)
				for idx in df[len_mask].index:
					failures.append(ValidationFailure(idx, self.name, f"[{c.col_name}] Longitud debe ser {exact_len_val}.", exact_len_sev))

			# 2.1. Longitud Mínima y Máxima (NUEVO)
			min_len_val, min_len_sev = c.resolve(c.min_len)
			if min_len_val is not None:
				min_len_mask = valid_values_mask & (s_str.str.len() < min_len_val)
				for idx in df[min_len_mask].index:
					failures.append(ValidationFailure(idx, self.name, f"[{c.col_name}] Longitud mínima permitida: {min_len_val}.", min_len_sev))

			max_len_val, max_len_sev = c.resolve(c.max_len)
			if max_len_val is not None:
				max_len_mask = valid_values_mask & (s_str.str.len() > max_len_val)
				for idx in df[max_len_mask].index:
					failures.append(ValidationFailure(idx, self.name, f"[{c.col_name}] Longitud máxima permitida: {max_len_val}.", max_len_sev))

			# 3. Rango Numérico (min_val / max_val)
			min_val, min_sev = c.resolve(c.min_val)
			if min_val is not None:
				# Falla si es menor que min_val O si no se pudo convertir a número
				min_mask = valid_values_mask & (s_num.isna() | (s_num < min_val))
				for idx in df[min_mask].index:
					failures.append(ValidationFailure(idx, self.name, f"[{c.col_name}] Debe ser >= {min_val}.", min_sev))

			max_val, max_sev = c.resolve(c.max_val)
			if max_val is not None:
				# Falla si es mayor que max_val O si no se pudo convertir a número
				max_mask = valid_values_mask & (s_num.isna() | (s_num > max_val))
				for idx in df[max_mask].index:
					failures.append(ValidationFailure(idx, self.name, f"[{c.col_name}] Debe ser <= {max_val}.", max_sev))

			# 3.1. Validación de Número Entero (Sin decimales)
			int_val, int_sev = c.resolve(c.is_integer)
			if int_val:
				# Falla si:
				# - No es numérico (s_num.isna())
				# - O tiene parte decimal real (s_num % 1 != 0)
				non_integer_mask = valid_values_mask & (s_num.isna() | (s_num % 1 != 0))
				for idx in df[non_integer_mask].index:
					failures.append(ValidationFailure(
						idx, 
						self.name, 
						f"[{c.col_name}] Debe ser un número entero (sin decimales).", 
						int_sev
					))

			# 4. Valores Permitidos (Enum / Lista)
			allowed_val, allowed_sev = c.resolve(c.allowed_values)
			if allowed_val is not None:
				allowed_clean = {str(v).strip() for v in allowed_val}
				allowed_mask = valid_values_mask & (~s_str.isin(allowed_clean))
				for idx in df[allowed_mask].index:
					failures.append(ValidationFailure(idx, self.name, f"[{c.col_name}] Valor no permitido.", allowed_sev))

			# 5. Expresiones Regulares
			regex_val, regex_sev = c.resolve(c.regex)
			if regex_val is not None:
				regex_mask = valid_values_mask & (~s_str.str.match(regex_val))
				for idx in df[regex_mask].index:
					failures.append(ValidationFailure(idx, self.name, f"[{c.col_name}] Formato inválido.", regex_sev))

			# 6. Predicado Vectorizado Personalizado
			custom_predicate_val, custom_predicate_sev = c.resolve(c.custom_predicate)
			if custom_predicate_val is not None:
				custom_err_mask = custom_predicate_val(s_raw)
				for idx in df[custom_err_mask].index:
					failures.append(ValidationFailure(idx, self.name, f"[{c.col_name}] {c.error_msg}", custom_predicate_sev))

		return failures
