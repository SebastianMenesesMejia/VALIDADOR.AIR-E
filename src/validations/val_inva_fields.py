"""Validaciones de campos acordadas para los formatos de inventario INVA."""

from dataclasses import dataclass

import pandas as pd

from lib.enums import Formats
from lib.functions import normalize_reference_code, resolve_column
from src.validation_system import (
    BaseValidation,
    EmptyValidationParams,
    RuleMetadata,
    Severity,
    ValidationFailure,
    ValidationParams,
    ValidationType,
)


INVA_FORMATS = {
    4: Formats.formato4_UC_transformadores,
    5: Formats.formato5_UC_compensaciones,
    6: Formats.formato6_UC_SE,
    7: Formats.formato7_UC_lineas,
    8: Formats.formato8_UC_eq_linea,
    9: Formats.formato9_UC_equipos_SE,
    10: Formats.formato10_CC,
    11: Formats.formato11_trafos_N1,
    12: Formats.formato12_redes_N1,
}
_FORMAT_NUMBER_BY_ENUM = {format_enum: number for number, format_enum in INVA_FORMATS.items()}

_FORMAT_BY_IUA_LENGTH = {
    4: (12, "1"),
    5: (12, "1"),
    6: (12, "1"),
    7: (12, "2"),
    8: (12, "2"),
    9: (12, "1"),
    10: (12, "1"),
    11: (10, "1"),
    12: (10, "2"),
}
_IUS_FORMATS = {4, 5, 6, 9, 10}
_IUL_FORMATS = {7, 8, 11, 12}
_NUMERIC_IUL_REFERENCE_FORMATS = {11, 12}
_PERCENTAGE_FORMATS = {4, 5, 6}
_EMPTY_VALUES = {"", "NAN", "NONE", "NAT", "NULL", "-", ".", "<NA>"}


@dataclass
class InvaFieldsValidationParams(ValidationParams):
    current_format: Formats
    evaluation_year: int


class InvaFieldsValidation(BaseValidation):
    """Comprueba reglas de campo INVA que no quedan cubiertas por el esquema genérico."""

    def __init__(self):
        super().__init__(
            name="Reglas específicas de campos INVA",
            v_type=ValidationType.BUSINESSLOGIC,
            severity=Severity.ERROR,
        )

    @staticmethod
    def _is_empty(value) -> bool:
        if pd.isna(value):
            return True
        return str(value).strip().upper() in _EMPTY_VALUES

    @staticmethod
    def _is_raw_numeric(df: pd.DataFrame, column: str, index: int) -> bool:
        marker = f"__RAW_NUMERIC__{column}"
        if marker not in df.columns:
            return True
        value = df.at[index, marker]
        return bool(value) if not pd.isna(value) else False

    def validate(
        self,
        df: pd.DataFrame,
        params: ValidationParams = EmptyValidationParams(),
    ) -> list[ValidationFailure]:
        if not isinstance(params, InvaFieldsValidationParams):
            raise TypeError(
                f"[{self.name}] Se esperaba '{InvaFieldsValidationParams.__name__}'"
            )
        if df.empty:
            return []

        format_number = _FORMAT_NUMBER_BY_ENUM[params.current_format]
        failures: list[ValidationFailure] = []

        def add_failure(index, field, found, expected, message):
            failures.append(
                ValidationFailure(
                    row_index=int(index),
                    rule_name=self.name,
                    message=message,
                    severity=Severity.ERROR,
                    field_name=field,
                    found_value=found,
                    expected_value=expected,
                    validation_type=ValidationType.BUSINESSLOGIC.name,
                )
            )

        def check_required(field: str, candidates: str | list[str] | None = None):
            column = resolve_column(df, candidates or field)
            if not column:
                raise ValueError(
                    f"[{self.name}] Falta la columna obligatoria '{field}' "
                    f"en la hoja {params.current_format.name}."
                )
            for index in df.index[df[column].map(self._is_empty)]:
                add_failure(
                    index,
                    column,
                    df.at[index, column],
                    "Un valor no vacío",
                    f"[{column}] es obligatorio y no puede estar vacío.",
                )
            return column

        def check_numeric_range(
            field: str,
            minimum: float,
            maximum: float | None = None,
            *,
            required: bool = False,
            raw_numeric_required: bool = False,
            exclusive_minimum: bool = False,
        ):
            column = resolve_column(df, field)
            if not column:
                if required:
                    raise ValueError(
                        f"[{self.name}] Falta la columna obligatoria '{field}' "
                        f"en la hoja {params.current_format.name}."
                    )
                return
            numbers = pd.to_numeric(df[column], errors="coerce")
            for index in df.index:
                value = df.at[index, column]
                if self._is_empty(value):
                    if required:
                        add_failure(
                            index,
                            column,
                            value,
                            f"Un número entre {minimum} y {maximum}",
                            f"[{column}] es obligatorio y debe ser numérico.",
                        )
                    continue
                if raw_numeric_required and not self._is_raw_numeric(df, column, index):
                    add_failure(
                        index,
                        column,
                        value,
                        "Un valor numérico almacenado como número en Excel",
                        f"[{column}] debe ser numérico; el valor original de Excel es texto.",
                    )
                    continue
                numeric_value = numbers.loc[index]
                below_minimum = (
                    numeric_value <= minimum
                    if exclusive_minimum and not pd.isna(numeric_value)
                    else numeric_value < minimum
                    if not pd.isna(numeric_value)
                    else True
                )
                if pd.isna(numeric_value) or below_minimum:
                    add_failure(
                        index,
                        column,
                        value,
                        f"{'>' if exclusive_minimum else '>='} {minimum}",
                        f"[{column}] debe ser numérico y {'mayor que' if exclusive_minimum else 'mayor o igual a'} {minimum}.",
                    )
                elif maximum is not None and numeric_value > maximum:
                    add_failure(
                        index,
                        column,
                        value,
                        f"<= {maximum}",
                        f"[{column}] debe ser menor o igual a {maximum}.",
                    )

        # Tipo Inventario se compara exactamente, sin normalizar espacios o mayúsculas.
        type_column = check_required("Tipo Inventario")
        if type_column:
            invalid_type = (
                ~df[type_column].isin(["INVA", "INVTR"])
                & ~df[type_column].map(self._is_empty)
            )
            for index in df.index[invalid_type]:
                add_failure(
                    index,
                    type_column,
                    df.at[index, type_column],
                    "INVA o INVTR exactos",
                    f"[{type_column}] solo admite exactamente 'INVA' o 'INVTR'.",
                )

        check_required("Código proyecto")

        # La plantilla de referencia no tiene IUA provisional en formatos 11 y 12.
        if 4 <= format_number <= 10:
            provisional_column = check_required("IUA provisional")
            if provisional_column:
                length, prefix = _FORMAT_BY_IUA_LENGTH[format_number]
                for index in df.index:
                    value = df.at[index, provisional_column]
                    if self._is_empty(value):
                        continue
                    normalized = str(value).strip()
                    if len(normalized) != length or not normalized.startswith(prefix):
                        add_failure(
                            index,
                            provisional_column,
                            value,
                            f"{length} caracteres e inicio '{prefix}'",
                            f"[{provisional_column}] debe tener {length} caracteres e iniciar con '{prefix}' en el formato {format_number}.",
                        )

        if format_number in _IUS_FORMATS:
            ius_column = check_required("IUS")
            if ius_column:
                for index in df.index:
                    value = df.at[index, ius_column]
                    if not self._is_empty(value) and len(str(value).strip()) != 4:
                        add_failure(
                            index,
                            ius_column,
                            value,
                            "Exactamente 4 caracteres",
                            f"[{ius_column}] debe tener exactamente 4 caracteres.",
                        )
        elif format_number in _IUL_FORMATS:
            check_required("IUL")

        if format_number in _PERCENTAGE_FORMATS:
            check_numeric_range(
                "Porcentaje uso",
                0,
                100,
                required=True,
                raw_numeric_required=True,
                exclusive_minimum=True,
            )

        # La definición de Campos INVA N234 no declara RPP como obligatorio.
        check_numeric_range("RPP", 0, 1, raw_numeric_required=True)

        for field in ("Salinidad", "Operación"):
            column = check_required(field)
            if column:
                invalid_values = (
                    ~df[column].isin(["S", "N"])
                    & ~df[column].map(self._is_empty)
                )
                for index in df.index[invalid_values]:
                    add_failure(
                        index,
                        column,
                        df.at[index, column],
                        "S o N exactos",
                        f"[{column}] solo admite 'S' o 'N' en mayúscula y sin espacios.",
                    )

        exit_year_column = resolve_column(df, "Año salida operación")
        if exit_year_column:
            for index in df.index[~df[exit_year_column].map(self._is_empty)]:
                add_failure(
                    index,
                    exit_year_column,
                    df.at[index, exit_year_column],
                    "Vacío",
                    f"[{exit_year_column}] debe estar vacío para un registro INVA.",
                )

        cost_fraction_column = resolve_column(df, "Fracción costo")
        if cost_fraction_column:
            check_numeric_range(
                cost_fraction_column,
                0,
                100,
                required=True,
                raw_numeric_required=True,
                exclusive_minimum=True,
            )

        investment_column = check_required("Tipo inversión")
        if investment_column:
            invalid_values = (
                ~df[investment_column].isin(["I", "II", "III", "IV"])
                & ~df[investment_column].map(self._is_empty)
            )
            for index in df.index[invalid_values]:
                add_failure(
                    index,
                    investment_column,
                    df.at[index, investment_column],
                    "I, II, III o IV exactos",
                    f"[{investment_column}] solo admite I, II, III o IV en mayúscula.",
                )

        adjusted_iua_column = check_required("IUA ajustado")
        if adjusted_iua_column:
            length, prefix = _FORMAT_BY_IUA_LENGTH[format_number]
            for index in df.index:
                value = df.at[index, adjusted_iua_column]
                if self._is_empty(value):
                    continue
                normalized = str(value).strip()
                if len(normalized) != length or not normalized.startswith(prefix):
                    add_failure(
                        index,
                        adjusted_iua_column,
                        value,
                        f"{length} caracteres e inicio '{prefix}'",
                        f"[{adjusted_iua_column}] debe tener {length} caracteres e iniciar con '{prefix}' en el formato {format_number}.",
                    )

        for field in ("Incluido en el plan de inversión aprobado", "ActivoReconocido"):
            column = resolve_column(df, field)
            if not column:
                continue

            type_values = df[type_column] if type_column else pd.Series("", index=df.index)
            numeric_values = pd.to_numeric(df[column], errors="coerce")
            for index in df.index:
                value = df.at[index, column]
                type_value = type_values.loc[index]
                expected = (
                    {"INVA": 1, "INVTR": 0}.get(type_value)
                    if isinstance(type_value, str)
                    else None
                )
                if not self._is_empty(value) and not self._is_raw_numeric(df, column, index):
                    add_failure(
                        index,
                        column,
                        value,
                        "Un valor numérico almacenado como número en Excel",
                        f"[{column}] debe ser numérico; el valor original de Excel es texto.",
                    )
                    continue
                numeric_value = numeric_values.loc[index]
                if expected is not None and (pd.isna(numeric_value) or numeric_value != expected):
                    add_failure(
                        index,
                        column,
                        value,
                        str(expected),
                        f"Cuando [Tipo Inventario] es '{type_value}', [{column}] debe ser {expected}.",
                    )
                elif not self._is_empty(value) and (pd.isna(numeric_value) or numeric_value not in (0, 1)):
                    add_failure(
                        index,
                        column,
                        value,
                        "0 o 1",
                        f"[{column}] debe ser numérico binario (0 o 1).",
                    )

        str_column = resolve_column(df, "STR construcción")
        if str_column:
            # La definición de campos también describe la codificación *S*/*N*.
            allowed_str_values = {"S", "N", "*S*", "*N*"}
            invalid_values = ~df[str_column].isin(allowed_str_values)
            for index in df.index[invalid_values]:
                add_failure(
                    index,
                    str_column,
                    df.at[index, str_column],
                    "S, N, *S* o *N*",
                    f"[{str_column}] debe indicar S o N.",
                )

        year_in_operation_column = resolve_column(df, "Año entrada operación")
        if year_in_operation_column:
            check_numeric_range(
                year_in_operation_column,
                1900,
                2028,
                required=False,
                raw_numeric_required=True,
            )

        real_year_column = resolve_column(df, "Año real entrada operación")
        if real_year_column:
            operation_column = resolve_column(df, "Operación")
            for index in df.index:
                value = df.at[index, real_year_column]
                operation = (
                    str(df.at[index, operation_column]).strip().upper()
                    if operation_column
                    else ""
                )
                if self._is_empty(value):
                    if operation == "S":
                        add_failure(
                            index,
                            real_year_column,
                            value,
                            "Un año real para los activos en operación",
                            f"[{real_year_column}] es obligatorio cuando [Operación] es 'S'.",
                        )
                    continue
                if not self._is_raw_numeric(df, real_year_column, index):
                    add_failure(
                        index,
                        real_year_column,
                        value,
                        "Año numérico almacenado como número en Excel",
                        f"[{real_year_column}] debe ser numérico; el valor original de Excel es texto.",
                    )
                    continue
                numeric_value = pd.to_numeric(value, errors="coerce")
                if pd.isna(numeric_value) or not float(numeric_value).is_integer():
                    add_failure(
                        index,
                        real_year_column,
                        value,
                        "Un año entero",
                        f"[{real_year_column}] debe ser un año entero.",
                    )
                elif numeric_value < 1900 or numeric_value > params.evaluation_year:
                    add_failure(
                        index,
                        real_year_column,
                        value,
                        f"Un año entre 1900 y {params.evaluation_year}",
                        f"[{real_year_column}] debe estar entre 1900 y el año de evaluación ({params.evaluation_year}).",
                    )

        return failures


@dataclass
class InvaCrossFormatValidationParams(ValidationParams):
    current_format: Formats
    reference_values: dict[str, set[str]]


class InvaCrossFormatValidation(BaseValidation):
    """Contrasta referencias de activos con las hojas básicas y el formato de transformadores."""

    def __init__(self):
        super().__init__(
            name="Referencias entre formatos INVA",
            v_type=ValidationType.INTERTABLE,
            severity=Severity.ERROR,
        )

    def validate(
        self,
        df: pd.DataFrame,
        params: ValidationParams = EmptyValidationParams(),
    ) -> list[ValidationFailure]:
        if not isinstance(params, InvaCrossFormatValidationParams):
            raise TypeError(
                f"[{self.name}] Se esperaba '{InvaCrossFormatValidationParams.__name__}'"
            )
        if df.empty:
            return []

        format_number = _FORMAT_NUMBER_BY_ENUM[params.current_format]
        references = params.reference_values
        failures: list[ValidationFailure] = []

        def check_reference(
            field: str,
            reference_key: str,
            expected_label: str,
            *,
            numeric: bool = False,
        ):
            column = resolve_column(df, field)
            valid_values = references.get(reference_key, set())
            if not column:
                return
            normalized = df[column].map(
                lambda value: normalize_reference_code(value, numeric=numeric)
            )
            nonempty = ~df[column].map(InvaFieldsValidation._is_empty)
            if not valid_values:
                for index in df.index[nonempty]:
                    value = df.at[index, column]
                    failures.append(
                        ValidationFailure(
                            row_index=int(index),
                            rule_name=self.name,
                            message=(
                                f"No fue posible verificar [{column}]='{value}' porque "
                                f"no hay referencias disponibles de {expected_label}."
                            ),
                            severity=Severity.WARNING,
                            field_name=column,
                            found_value=value,
                            expected_value=f"Referencia disponible de {expected_label}",
                            validation_type=ValidationType.INTERTABLE.name,
                        )
                    )
                return
            invalid = nonempty & ~normalized.isin(valid_values)
            for index in df.index[invalid]:
                value = df.at[index, column]
                failures.append(
                    ValidationFailure(
                        row_index=int(index),
                        rule_name=self.name,
                        message=f"[{column}]='{value}' no se encontró en {expected_label}.",
                        severity=Severity.ERROR,
                        field_name=column,
                        found_value=value,
                        expected_value=f"Un código existente en {expected_label}",
                        validation_type=ValidationType.INTERTABLE.name,
                    )
                )

        if format_number in _IUS_FORMATS:
            check_reference("IUS", "IUS", "formato2_basicaSE")
        if format_number in _IUL_FORMATS:
            numeric_iul = format_number in _NUMERIC_IUL_REFERENCE_FORMATS
            check_reference(
                "IUL",
                "IUL_NUMERIC" if numeric_iul else "IUL",
                "formato3_basicaLineas",
                numeric=numeric_iul,
            )
        if format_number == 6:
            check_reference(
                "IUA Transformador",
                "IUA_FORMATO4",
                "formato4_UC_transformadores",
            )
            check_reference(
                "IUL Línea",
                "IUL",
                "formato3_basicaLineas",
            )

        return failures


INVA_FIELDS_META = RuleMetadata(
    label="Reglas específicas de campos INVA",
    default_col="Reglas específicas INVA",
    rule_class=InvaFieldsValidation,
    build_params=lambda env: InvaFieldsValidationParams(
        current_format=env["current_format"],
        evaluation_year=env["eval_start"],
    ),
)

INVA_CROSS_FORMAT_META = RuleMetadata(
    label="Referencias entre formatos INVA",
    default_col="Referencias entre formatos INVA",
    rule_class=InvaCrossFormatValidation,
    build_params=lambda env: InvaCrossFormatValidationParams(
        current_format=env["current_format"],
        reference_values=env.get("inva_reference_values", {}),
    ),
)
