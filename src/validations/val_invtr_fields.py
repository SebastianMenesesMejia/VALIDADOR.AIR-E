"""Validaciones específicas del inventario de ejecución de inversiones (INVTR).

Las reglas se derivan de las hojas `Campos INVTR N1` y `Campos INVTR N234` de
`OR_INVTR_AñoN_Rev2.xlsx`: campos obligatorios, binarios, rangos, consistencia
entre activo construido y causa de no ejecución, y codificación IUA/IUA elemento.
"""

from dataclasses import dataclass, field

import pandas as pd

from lib.enums import Formats, InventoriesColumn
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
from src.validations.val_inva_fields import (
    InvaCrossFormatValidation,
    InvaCrossFormatValidationParams,
)


INVTR_FORMATS = {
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
_FORMAT_NUMBER_BY_ENUM = {enum: number for number, enum in INVTR_FORMATS.items()}

# Misma convención de longitud/prefijo usada por INVA para los formatos CREG.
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
_EMPTY_VALUES = {"", "NAN", "NONE", "NAT", "NULL", "-", ".", "<NA>"}
_PSN_ALLOWED = {1 / 3, 1 / 2, 1.0}


@dataclass
class InvtrFieldsValidationParams(ValidationParams):
    current_format: Formats
    evaluation_year: int
    deviation_causes: set[str] | None = None
    inva_plan_iuas: set[str] = field(default_factory=set)
    brafo_iuas: set[str] = field(default_factory=set)


class InvtrFieldsValidation(BaseValidation):
    """Comprueba los campos propios del reporte INVTR."""

    def __init__(self):
        super().__init__(
            name="Reglas específicas de campos INVTR",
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
        if not isinstance(params, InvtrFieldsValidationParams):
            raise TypeError(
                f"[{self.name}] Se esperaba '{InvtrFieldsValidationParams.__name__}'"
            )
        if df.empty:
            return []

        format_number = _FORMAT_NUMBER_BY_ENUM[params.current_format]
        failures: list[ValidationFailure] = []

        def add_failure(index, field, found, expected, message, severity=Severity.ERROR):
            failures.append(
                ValidationFailure(
                    row_index=int(index),
                    rule_name=self.name,
                    message=message,
                    severity=severity,
                    field_name=field,
                    found_value=found,
                    expected_value=expected,
                    validation_type=ValidationType.BUSINESSLOGIC.name,
                )
            )

        def required_column(field: str, candidates: str | list[str] | None = None) -> str:
            column = resolve_column(df, candidates or field)
            if not column:
                raise ValueError(
                    f"[{self.name}] Falta la columna obligatoria '{field}' "
                    f"en la hoja {params.current_format.name}."
                )
            return column

        def optional_column(field: str, candidates: str | list[str] | None = None) -> str | None:
            return resolve_column(df, candidates or field)

        def check_numeric_range(
            field: str,
            minimum: float,
            maximum: float | None = None,
            *,
            required: bool = False,
            exclusive_minimum: bool = False,
            allowed: set[float] | None = None,
        ) -> None:
            column = optional_column(field)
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
                            "Un valor numérico",
                            f"[{column}] es obligatorio y debe ser numérico.",
                        )
                    continue
                if not self._is_raw_numeric(df, column, index):
                    add_failure(
                        index,
                        column,
                        value,
                        "Un valor numérico almacenado como número en Excel",
                        f"[{column}] debe ser numérico; el valor original de Excel es texto.",
                    )
                    continue

                number = numbers.loc[index]
                if pd.isna(number):
                    add_failure(
                        index,
                        column,
                        value,
                        "Un valor numérico",
                        f"[{column}] debe ser numérico.",
                    )
                    continue
                if allowed is not None:
                    if not any(abs(float(number) - option) < 1e-9 for option in allowed):
                        add_failure(
                            index,
                            column,
                            value,
                            ", ".join(str(round(option, 4)) for option in sorted(allowed)),
                            f"[{column}] debe ser uno de los valores permitidos.",
                        )
                    continue
                below_minimum = number <= minimum if exclusive_minimum else number < minimum
                if below_minimum:
                    add_failure(
                        index,
                        column,
                        value,
                        f"{'>' if exclusive_minimum else '>='} {minimum}",
                        f"[{column}] debe ser {'mayor que' if exclusive_minimum else 'mayor o igual a'} {minimum}.",
                    )
                elif maximum is not None and number > maximum:
                    add_failure(
                        index,
                        column,
                        value,
                        f"<= {maximum}",
                        f"[{column}] debe ser menor o igual a {maximum}.",
                    )

        def check_binary(field: str) -> str:
            column = required_column(field)
            numbers = pd.to_numeric(df[column], errors="coerce")
            for index in df.index:
                value = df.at[index, column]
                if self._is_empty(value):
                    add_failure(
                        index,
                        column,
                        value,
                        "0 o 1",
                        f"[{column}] es obligatorio y debe ser 0 o 1.",
                    )
                    continue
                number = numbers.loc[index]
                if pd.isna(number) or number not in (0, 1) or not self._is_raw_numeric(df, column, index):
                    add_failure(
                        index,
                        column,
                        value,
                        "0 o 1",
                        f"[{column}] debe ser numérico binario (0 o 1).",
                    )
            return column

        length, prefix = _FORMAT_BY_IUA_LENGTH[format_number]
        # En N1 el bloque coincidente es el primero de la codificación CREG;
        # en N234 la plantilla exige literalmente los primeros 9 caracteres.
        prefix_length = 4 if format_number in (11, 12) else 9

        iua_column = required_column("IUA ajustado")
        included_column = check_binary("Incluido en el plan de inversión aprobado")
        built_column = check_binary("Activo Construido y en Operación")

        for index in df.index:
            value = df.at[index, iua_column]
            if self._is_empty(value):
                add_failure(
                    index,
                    iua_column,
                    value,
                    f"{length} caracteres e inicio '{prefix}'",
                    f"[{iua_column}] es obligatorio y no puede estar vacío.",
                )
                continue
            normalized = str(value).strip()
            if len(normalized) != length or not normalized.startswith(prefix):
                add_failure(
                    index,
                    iua_column,
                    value,
                    f"{length} caracteres e inicio '{prefix}'",
                    f"[{iua_column}] debe tener {length} caracteres e iniciar con '{prefix}' en el formato {format_number}.",
                )

        element_column = optional_column("IUA elemento")
        if element_column:
            code_column = optional_column("Código elemento")
            for index in df.index:
                adjusted = str(df.at[index, iua_column]).strip()
                element_value = df.at[index, element_column]
                if self._is_empty(element_value):
                    continue
                element = str(element_value).strip()
                if len(element) != length:
                    add_failure(
                        index,
                        element_column,
                        element_value,
                        f"{length} caracteres",
                        f"[{element_column}] debe tener {length} caracteres.",
                    )
                if element != adjusted and not element.startswith(adjusted[:prefix_length]):
                    add_failure(
                        index,
                        element_column,
                        element_value,
                        f"Los primeros {prefix_length} caracteres de '{adjusted}'",
                        f"Los primeros {prefix_length} caracteres de [{element_column}] "
                        "deben corresponder a [IUA ajustado].",
                    )
                if code_column and element != adjusted and self._is_empty(df.at[index, code_column]):
                    add_failure(
                        index,
                        code_column,
                        df.at[index, code_column],
                        "Un código de elemento",
                        f"[{code_column}] es obligatorio cuando [IUA elemento] difiere de [IUA ajustado].",
                    )

        check_numeric_range("RPP", 0, 1)
        check_numeric_range("CR", 0)
        check_numeric_range("Cantidad", 0, exclusive_minimum=True)
        check_numeric_range("Capacidad", 0, exclusive_minimum=True)
        check_numeric_range("PU", 0, 100)
        check_numeric_range("FU", 0, 100)
        check_numeric_range("Psn", 0, 1, allowed=_PSN_ALLOWED)

        cause_column = required_column("Causa de la no ejecución de la inversión")
        valid_causes = {
            str(value).strip().casefold()
            for value in (params.deviation_causes or set())
            if not self._is_empty(value)
        }
        built_numbers = pd.to_numeric(df[built_column], errors="coerce")
        for index in df.index:
            cause = df.at[index, cause_column]
            built = built_numbers.loc[index]
            if built == 1:
                if not self._is_empty(cause):
                    add_failure(
                        index,
                        cause_column,
                        cause,
                        "Vacío cuando el activo está construido y en operación",
                        f"[{cause_column}] debe estar vacío cuando [Activo Construido y en Operación] es 1.",
                    )
                continue
            if built != 0:
                continue
            if self._is_empty(cause):
                add_failure(
                    index,
                    cause_column,
                    cause,
                    "Una causa de la hoja 'Causas desviación ejecución'",
                    f"[{cause_column}] es obligatoria cuando [Activo Construido y en Operación] es 0.",
                )
                continue
            if len(str(cause).strip()) > 200:
                add_failure(
                    index,
                    cause_column,
                    cause,
                    "Máximo 200 caracteres",
                    f"[{cause_column}] no puede superar los 200 caracteres.",
                )
            if valid_causes and str(cause).strip().casefold() not in valid_causes:
                add_failure(
                    index,
                    cause_column,
                    cause,
                    "Una causa listada en 'Causas desviación ejecución'",
                    f"[{cause_column}] no corresponde a una causa de la hoja 'Causas desviación ejecución'.",
                )
            elif not valid_causes:
                add_failure(
                    index,
                    cause_column,
                    cause,
                    "Catálogo de causas disponible",
                    "No fue posible verificar la causa porque la hoja 'Causas desviación ejecución' no está disponible.",
                    severity=Severity.WARNING,
                )

        replacement_column = optional_column(
            "IUA remplazado", InventoriesColumn.IUA_REEMPLAZADO.value
        )
        investment_column = optional_column(
            "Tipo inversión", InventoriesColumn.TIPO_INVERSION.value
        )
        if replacement_column:
            for index in df.index:
                value = df.at[index, replacement_column]
                if self._is_empty(value):
                    investment = (
                        str(df.at[index, investment_column]).strip().upper()
                        if investment_column and not self._is_empty(df.at[index, investment_column])
                        else ""
                    )
                    if investment in {"I", "III", "1", "3"}:
                        add_failure(
                            index,
                            replacement_column,
                            value,
                            "El IUA ajustado del activo remplazado",
                            f"[{replacement_column}] es obligatorio cuando [Tipo inversión] es {investment}.",
                        )
                    continue
                normalized = str(value).strip()
                if len(normalized) != length:
                    add_failure(
                        index,
                        replacement_column,
                        value,
                        f"{length} caracteres",
                        f"[{replacement_column}] debe tener {length} caracteres.",
                    )

        # Cruces regulatorios: el IUA del plan aprobado debe existir en INVA y el
        # IUA remplazado debe corresponder a un activo reportado en BRAFO.
        inva_plan = {
            normalize_reference_code(value)
            for value in (params.inva_plan_iuas or set())
        }
        brafo_reference = {
            normalize_reference_code(value)
            for value in (params.brafo_iuas or set())
        }
        included_numbers = pd.to_numeric(df[included_column], errors="coerce")
        for index in df.index:
            if inva_plan and included_numbers.loc[index] == 1:
                plan_iua = normalize_reference_code(df.at[index, iua_column])
                if plan_iua and plan_iua not in inva_plan:
                    add_failure(
                        index,
                        iua_column,
                        df.at[index, iua_column],
                        "Un IUA ajustado reportado en INVA",
                        f"[{iua_column}] está marcado como incluido en el plan aprobado, "
                        "pero no aparece en el inventario INVA de los períodos evaluados.",
                    )

            if not replacement_column or not brafo_reference:
                continue
            investment = (
                str(df.at[index, investment_column]).strip().upper()
                if investment_column and not self._is_empty(df.at[index, investment_column])
                else ""
            )
            if investment not in {"I", "III", "1", "3"}:
                continue
            replaced_value = df.at[index, replacement_column]
            if self._is_empty(replaced_value):
                continue
            replaced_iua = normalize_reference_code(replaced_value)
            if replaced_iua and replaced_iua not in brafo_reference:
                add_failure(
                    index,
                    replacement_column,
                    replaced_value,
                    "Un IUA ajustado reportado en BRAFO",
                    f"[{replacement_column}] no aparece en BRAFO; debe corresponder al activo "
                    "remplazado usado para el cálculo de la variable BRAFO.",
                )

        return failures


class InvtrCrossFormatValidation(InvaCrossFormatValidation):
    """Contrasta IUS/IUL/IUA del INVTR contra los formatos básicos del INVA."""

    def __init__(self):
        super().__init__()
        self.name = "Referencias INVTR vs formatos INVA"


INVTR_FIELDS_META = RuleMetadata(
    label="Reglas específicas de campos INVTR",
    default_col="Reglas específicas INVTR",
    rule_class=InvtrFieldsValidation,
    build_params=lambda env: InvtrFieldsValidationParams(
        current_format=env["current_format"],
        evaluation_year=env["eval_start"],
        deviation_causes=env.get("invtr_deviation_causes", set()),
        inva_plan_iuas=env.get("inva_plan_iuas", set()),
        brafo_iuas=env.get("brafo_iuas", set()),
    ),
)

INVTR_CROSS_FORMAT_META = RuleMetadata(
    label="Referencias INVTR vs formatos INVA",
    default_col="Referencias INVTR vs INVA",
    rule_class=InvtrCrossFormatValidation,
    build_params=lambda env: InvaCrossFormatValidationParams(
        current_format=env["current_format"],
        reference_values=env.get("inva_reference_values", {}),
    ),
)
