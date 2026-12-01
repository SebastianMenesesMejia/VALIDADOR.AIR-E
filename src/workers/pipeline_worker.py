"""
Trabajador en segundo plano para el pipeline de auditoría de inventarios CREG.
Ejecuta la validación masiva, consolida resultados y exporta a Excel sin bloquear la interfaz.

Admite una ejecución con varios informes (por ejemplo INVA + INVTR + BRAFO):
cada informe conserva su propio registro de reglas, se procesa por formato y
todos los hallazgos se escriben en un único libro de Excel.
"""

import os
import re
from datetime import datetime
import pandas as pd
from PyQt5.QtCore import QThread, pyqtSignal

from src.asset_inventories import AssetInventory, get_sources_registry
from lib.enums import (
    AssetInventoryType,
    CONSOLIDATED_MODE,
    CONSOLIDATED_REPORT_TYPES,
    Formats,
    SUPPORTED_REPORT_TYPES,
)
from src.validation_system import ValidationEngine
from lib.functions import (
    add_validation_detailed_column,
    get_file_year_index,
    normalize_reference_code,
    reorder_validation_columns,
    resolve_column,
    style_all_excel_sheets,
)
from src.config_validations import VALIDATIONS_REGISTRY
from lib.paths import DataPaths


_INVENTORY_PATH_BUILDERS = {
    AssetInventoryType.BRA0.value: DataPaths.get_bra0_file_path,
    AssetInventoryType.INVA.value: DataPaths.get_inva_file_path,
    AssetInventoryType.INVTR.value: DataPaths.get_invtr_file_path,
    AssetInventoryType.BRAFO.value: DataPaths.get_brafo_file_path,
}

_FAILURE_COLUMNS = [
    "Informe",
    "Archivo",
    "Hoja",
    "Formato",
    "Fila",
    "Campo",
    "Valor encontrado",
    "Valor esperado",
    "Regla",
    "Tipo de validación",
    "Severidad",
    "Detalle",
]


def _failure_field_name(failure) -> str:
    if failure.field_name:
        return failure.field_name
    match = re.search(r"\[([^\]]+)\]", failure.message)
    return match.group(1) if match else failure.rule_name


def _safe_sheet_name(name: str) -> str:
    """Adapta un nombre al límite de 31 caracteres de Excel sin caracteres inválidos."""
    cleaned = re.sub(r"[\\/*?:\[\]]", "_", str(name)).strip("'")
    return (cleaned or "Hoja")[:31]


def _resolve_report_types(params: dict) -> list[str]:
    """Interpreta `report_types` y mantiene compatibilidad con `report_type`."""
    raw = params.get("report_types")
    if raw is None:
        raw = [params.get("report_type", AssetInventoryType.BRA0.value)]
    if isinstance(raw, str):
        raw = [raw]

    report_types: list[str] = []
    for item in raw:
        value = str(item).strip()
        if value in {CONSOLIDATED_MODE, "CONSOLIDADO", "CONSOLIDATED", "TODOS"}:
            candidates = CONSOLIDATED_REPORT_TYPES
        else:
            candidates = [value]
        for candidate in candidates:
            if candidate in SUPPORTED_REPORT_TYPES and candidate not in report_types:
                report_types.append(candidate)

    if not report_types:
        raise ValueError(
            "No se reconoció ningún tipo de informe. Los valores válidos son: "
            + ", ".join(SUPPORTED_REPORT_TYPES)
        )
    return report_types


def _add_reference_codes(
    reference_values: dict[str, set[str]],
    dataframe: pd.DataFrame,
    column_name: str,
    reference_key: str,
    *,
    numeric: bool = False,
) -> None:
    if dataframe.empty or column_name not in dataframe.columns:
        return
    values = dataframe[column_name].map(
        lambda value: normalize_reference_code(value, numeric=numeric)
    )
    reference_values.setdefault(reference_key, set()).update(
        value for value in values if value not in {"", "NAN", "NONE", "-", ".", "<NA>"}
    )


class PipelineWorker(QThread):
    """
    QThread especializado en ejecutar el procesamiento secuencial y vectorizado
    de las auditorías técnicas sobre los formatos seleccionados.
    """

    progress_signal = pyqtSignal(str, float)
    finished_signal = pyqtSignal(bool, str)

    def __init__(self, params: dict):
        super().__init__()
        self.params = params
        self._is_cancelled = False

    def cancel(self):
        """Método público para solicitar la cancelación segura del proceso."""
        self._is_cancelled = True

    def run(self):
        try:
            report_types = _resolve_report_types(self.params)
            active_rules = self.params["selected_validations"]
            selected_formats = self.params["selected_formats"]

            if not selected_formats:
                self.finished_signal.emit(False, "Debe seleccionar al menos un formato para evaluar.")
                return

            if not any(active_rules.values()):
                self.finished_signal.emit(False, "Debe activar al menos una regla de validación.")
                return

            source_root = self.params.get("source_root_path")
            reports_need_folder = [
                report_type
                for report_type in report_types
                if report_type != AssetInventoryType.BRA0.value
            ]
            if reports_need_folder and (not source_root or not os.path.isdir(source_root)):
                self.finished_signal.emit(
                    False,
                    "Seleccione una carpeta de fuentes válida antes de iniciar.\n"
                    "La auditoría necesita los libros de: " + ", ".join(reports_need_folder) + ".",
                )
                return
            if self.params["eval_start"] > self.params["eval_end"]:
                self.finished_signal.emit(
                    False, "El año inicial de evaluación no puede superar el año final."
                )
                return
            if not self.params.get("output_excel_path", "").lower().endswith(".xlsx"):
                self.finished_signal.emit(
                    False, "Seleccione una ruta de salida con extensión .xlsx."
                )
                return

            self.progress_signal.emit("Inicializando fuentes de datos y configuración de columnas...", 0.05)

            # Recargar configuración de columnas en tiempo real por si el usuario editó columnas.json
            from lib.column_config import load_columns_config
            load_columns_config()

            if source_root and os.path.exists(source_root):
                DataPaths.set_root_path(source_root)

            hist_start_idx = get_file_year_index(self.params["hist_start"])
            hist_end_idx = get_file_year_index(self.params["hist_end"])
            eval_start_idx = get_file_year_index(self.params["eval_start"])
            eval_end_idx = get_file_year_index(self.params["eval_end"])

            min_src_idx = min(hist_start_idx, eval_start_idx)
            max_src_idx = max(hist_end_idx, eval_end_idx)
            inventories_source = get_sources_registry(
                min_src_idx, max_src_idx, uucc_path=self.params.get("uucc_file_path")
            )

            sources_by_type = {
                AssetInventoryType.BRA0.value: inventories_source.bra0,
                AssetInventoryType.INVA.value: inventories_source.inva,
                AssetInventoryType.INVTR.value: inventories_source.invtr,
                AssetInventoryType.BRAFO.value: inventories_source.brafo,
            }

            for report_type in report_types:
                if report_type == AssetInventoryType.BRA0.value:
                    continue
                if eval_start_idx < 1:
                    self.finished_signal.emit(
                        False,
                        f"{report_type} no tiene archivo para 2020 (Año0); seleccione años desde 2021. "
                        "Año0 corresponde al inventario BRA0.",
                    )
                    return

                missing_files = []
                group = sources_by_type.get(report_type, {})
                for year in range(eval_start_idx, eval_end_idx + 1):
                    inventory = group.get(year)
                    expected_path = (
                        inventory.get_path()
                        if inventory
                        else _INVENTORY_PATH_BUILDERS[report_type](year)
                    )
                    if not inventory or not os.path.isfile(expected_path):
                        missing_files.append(expected_path)
                if missing_files:
                    self.finished_signal.emit(
                        False,
                        f"Faltan archivos {report_type} para el rango de evaluación:\n"
                        + "\n".join(missing_files),
                    )
                    return

            output_path = os.path.normcase(
                os.path.realpath(self.params["output_excel_path"])
            )
            source_paths = [
                inventory.get_path()
                for inventory_group in sources_by_type.values()
                for inventory in inventory_group.values()
                if os.path.isfile(inventory.get_path())
            ]
            uucc_path = self.params.get("uucc_file_path")
            if uucc_path and os.path.isfile(uucc_path):
                source_paths.append(uucc_path)
            if output_path in {
                os.path.normcase(os.path.realpath(path)) for path in source_paths
            }:
                self.finished_signal.emit(
                    False,
                    "El archivo de salida coincide con un archivo fuente. "
                    "Elija otra ruta para proteger los datos originales.",
                )
                return

            # Referencias IUS/IUL/IUA de los libros INVA, usadas también por INVTR.
            inva_reference_values: dict[str, set[str]] = {}
            if any(
                report_type in (AssetInventoryType.INVA.value, AssetInventoryType.INVTR.value)
                for report_type in report_types
            ):
                for inventory in inventories_source.inva.values():
                    if not os.path.isfile(inventory.get_path()):
                        continue
                    _add_reference_codes(
                        inva_reference_values,
                        inventory.get_auxiliary_data("formato2_basicaSE"),
                        "IUS",
                        "IUS",
                    )
                    _add_reference_codes(
                        inva_reference_values,
                        inventory.get_auxiliary_data("formato3_basicaLineas"),
                        "IUL",
                        "IUL",
                    )
                    _add_reference_codes(
                        inva_reference_values,
                        inventory.get_auxiliary_data("formato3_basicaLineas"),
                        "IUL",
                        "IUL_NUMERIC",
                        numeric=True,
                    )
                    transformer_data = inventory.get_data(Formats.formato4_UC_transformadores)
                    for column in ("IUA ajustado", "IUA provisional"):
                        _add_reference_codes(
                            inva_reference_values,
                            transformer_data,
                            column,
                            "IUA_FORMATO4",
                        )

            # Catálogos para los cruces oficiales de INVTR: plan aprobado (INVA)
            # y activos remplazados usados en el cálculo BRAFO (BRAFO).
            inva_plan_codes: dict[str, set[str]] = {}
            brafo_codes: dict[str, set[str]] = {}
            if AssetInventoryType.INVTR.value in report_types:
                for inventory in inventories_source.inva.values():
                    if not os.path.isfile(inventory.get_path()):
                        continue
                    for current_format in selected_formats:
                        inva_data = inventory.get_data(current_format)
                        for column in ("IUA ajustado", "IUA", "IUA provisional"):
                            _add_reference_codes(inva_plan_codes, inva_data, column, "PLAN")
                for inventory in inventories_source.brafo.values():
                    if not os.path.isfile(inventory.get_path()):
                        continue
                    for current_format in selected_formats:
                        brafo_data = inventory.get_data(current_format)
                        for column in ("IUA ajustado", "IUA"):
                            _add_reference_codes(brafo_codes, brafo_data, column, "IUA")

            inva_plan_iuas = inva_plan_codes.get("PLAN", set())
            brafo_iuas = brafo_codes.get("IUA", set())

            # Catálogo de causas de desviación declarado en el propio libro INVTR.
            invtr_deviation_causes: set[str] = set()
            if AssetInventoryType.INVTR.value in report_types:
                for inventory in inventories_source.invtr.values():
                    if not os.path.isfile(inventory.get_path()):
                        continue
                    causes_df = inventory.get_auxiliary_data(
                        "Causas desviación ejecución", header_row=1
                    )
                    cause_column = resolve_column(
                        causes_df,
                        ["Causa", "Causa de la no ejecución de la inversión", "Descripción"],
                    )
                    if not cause_column:
                        continue
                    invtr_deviation_causes.update(
                        str(value).strip()
                        for value in causes_df[cause_column].dropna().tolist()
                        if str(value).strip()
                    )

            evaluated_sources = {
                report_type: {
                    year: inventory
                    for year, inventory in sources_by_type.get(report_type, {}).items()
                    if eval_start_idx <= year <= eval_end_idx
                }
                for report_type in report_types
            }

            final_reports_by_sheet: dict[str, pd.DataFrame] = {}
            final_failures_report = pd.DataFrame()
            rows_by_sheet: dict[str, int] = {}
            correct_by_sheet: dict[str, int] = {}
            processed_segments: list[dict] = []
            processed_files: set[str] = set()
            consolidated = len(report_types) > 1
            total_steps = max(1, len(report_types) * len(selected_formats))
            current_step = 0

            for report_type in report_types:
                registry_config = VALIDATIONS_REGISTRY.get(report_type, {})
                if not registry_config:
                    continue

                for current_format in selected_formats:
                    if self._is_cancelled:
                        self.finished_signal.emit(False, "🛑 Proceso cancelado por el usuario.")
                        return

                    current_step += 1
                    progress_ratio = 0.1 + (current_step / total_steps) * 0.75
                    self.progress_signal.emit(
                        f"📋 {report_type} · Formato {current_format.name}...",
                        progress_ratio,
                    )

                    strict_read = report_type in (
                        AssetInventoryType.INVA.value,
                        AssetInventoryType.INVTR.value,
                    )
                    format_dfs = [
                        inventory.get_data(current_format, strict=strict_read)
                        for inventory in evaluated_sources[report_type].values()
                    ]
                    df_format_consolidated = pd.concat(format_dfs, ignore_index=True)
                    if df_format_consolidated.empty:
                        continue

                    sheet_name = (
                        current_format.name
                        if not consolidated
                        else _safe_sheet_name(f"{report_type}_{current_format.name}")
                    )
                    if sheet_name in final_reports_by_sheet:
                        sheet_name = _safe_sheet_name(f"{report_type[:3]}_{current_format.name}")

                    rows_by_sheet[sheet_name] = len(df_format_consolidated)
                    if "__SOURCE_FILE__" in df_format_consolidated.columns:
                        processed_files.update(
                            str(value)
                            for value in df_format_consolidated["__SOURCE_FILE__"].dropna().unique()
                        )

                    # Para la unicidad del mismo año se comparan también los
                    # informes vecinos de la corrida consolidada (INVA/INVTR/BRAFO).
                    cross_report_frames: list[pd.DataFrame] = []
                    for other_report_type, source_group in evaluated_sources.items():
                        if other_report_type == report_type:
                            continue
                        for inventory in source_group.values():
                            if not os.path.isfile(inventory.get_path()):
                                continue
                            other_df = inventory.get_data(current_format)
                            if other_df.empty:
                                continue
                            other_df = other_df.copy()
                            other_df["__CROSS_REPORT__"] = other_report_type
                            cross_report_frames.append(other_df)
                    cross_report_reference = (
                        pd.concat(cross_report_frames, ignore_index=True)
                        if cross_report_frames else pd.DataFrame()
                    )

                    val_engine = ValidationEngine(df_format_consolidated)
                    env = {
                        "report_type": report_type,
                        "report_types": report_types,
                        "current_format": current_format,
                        "eval_start": self.params["eval_start"],
                        "eval_end": self.params["eval_end"],
                        "hist_start": self.params["hist_start"],
                        "hist_end": self.params["hist_end"],
                        "eval_start_idx": eval_start_idx,
                        "eval_end_idx": eval_end_idx,
                        "hist_start_idx": hist_start_idx,
                        "hist_end_idx": hist_end_idx,
                        "total_years": self.params["total_years"],
                        "df_cols": df_format_consolidated.columns.to_list(),
                        "inventories_source": inventories_source,
                        "cross_report_reference": cross_report_reference,
                        "inva_reference_values": inva_reference_values,
                        "inva_plan_iuas": inva_plan_iuas,
                        "brafo_iuas": brafo_iuas,
                        "invtr_deviation_causes": invtr_deviation_causes,
                    }

                    active_rule_instances = {}
                    for rule_key, is_active in active_rules.items():
                        if self._is_cancelled:
                            self.finished_signal.emit(False, "🛑 Proceso cancelado por el usuario.")
                            return
                        if not is_active or rule_key not in registry_config:
                            continue

                        rule_meta = registry_config[rule_key]
                        if rule_meta.applicable_formats is not None:
                            aplica_regla = current_format.name in [
                                aplica_format.name for aplica_format in rule_meta.applicable_formats
                            ]
                            if not aplica_regla:
                                continue

                        rule_instance = rule_meta.rule_class()
                        params_instance = rule_meta.build_params(env)
                        val_engine.add_rule(rule_instance, params_instance)
                        active_rule_instances[rule_key] = rule_instance

                    try:
                        df_format_consolidated, all_failures, _ = val_engine.run()
                    except Exception as exc:
                        raise RuntimeError(
                            f"Falló la validación de {report_type} en el formato "
                            f"{current_format.name}: {exc}"
                        ) from exc

                    validation_types = {
                        rule.name: rule.v_type.name
                        for rule in active_rule_instances.values()
                    }

                    for rule_key, rule_instance in active_rule_instances.items():
                        if not self.params["selected_details"].get(rule_key, False):
                            continue
                        custom_col_name = self.params["val_col_names"].get(rule_key, "")
                        if custom_col_name.strip():
                            add_validation_detailed_column(
                                df=df_format_consolidated,
                                failures=all_failures,
                                rule_name=rule_instance.name,
                                val_column_name=custom_col_name.strip(),
                            )

                    year_tracking_col = AssetInventory.CUSTOM_YEAR_COLUMN_NAME
                    df_format_consolidated = df_format_consolidated.drop(
                        columns=[year_tracking_col], errors="ignore"
                    )

                    def source_value(failure, column: str):
                        row_number = (
                            failure.row_index
                            if isinstance(failure.row_index, int)
                            else failure.row_index[0]
                        )
                        if column in df_format_consolidated.columns and row_number in df_format_consolidated.index:
                            return df_format_consolidated.at[row_number, column]
                        return "" if column != "Fila" else row_number + 2

                    df_report = pd.DataFrame([
                        {
                            "Informe": report_type,
                            "Archivo": (
                                source_value(failure, "__SOURCE_FILE__")
                                if "__SOURCE_FILE__" in df_format_consolidated.columns
                                else ""
                            ),
                            "Hoja": current_format.name,
                            "Formato": current_format.name,
                            "Fila": source_value(failure, "__SOURCE_EXCEL_ROW__"),
                            "Campo": _failure_field_name(failure),
                            "Valor encontrado": (
                                failure.found_value
                                if failure.found_value is not None
                                else source_value(failure, _failure_field_name(failure))
                            ),
                            "Valor esperado": failure.expected_value,
                            "Regla": failure.rule_name,
                            "Tipo de validación": (
                                failure.validation_type or validation_types.get(failure.rule_name, "")
                            ),
                            "Severidad": failure.severity.value,
                            "Detalle": failure.message,
                        }
                        for failure in all_failures
                    ])

                    internal_columns = [
                        column for column in df_format_consolidated.columns
                        if column.startswith("__")
                    ]
                    df_format_consolidated = df_format_consolidated.drop(
                        columns=internal_columns, errors="ignore"
                    )
                    final_reports_by_sheet[sheet_name] = reorder_validation_columns(
                        df_format_consolidated
                    )
                    final_failures_report = pd.concat(
                        [final_failures_report, df_report], ignore_index=True
                    )
                    correct_by_sheet[sheet_name] = int(
                        (
                            final_reports_by_sheet[sheet_name].get(
                                "ESTADO_VALIDACION", pd.Series(dtype=str)
                            )
                            == "CUMPLE"
                        ).sum()
                    )
                    processed_segments.append({
                        "Informe": report_type,
                        "Formato": current_format.name,
                        "Hoja": sheet_name,
                        "Registros revisados": rows_by_sheet[sheet_name],
                    })

            if not final_reports_by_sheet:
                self.finished_signal.emit(
                    False,
                    "No se encontraron registros en los formatos seleccionados. "
                    "Verifique que las hojas existan y contengan datos.",
                )
                return

            self.progress_signal.emit("💾 Escribiendo hojas del archivo Excel...", 0.90)
            output_dir = os.path.dirname(self.params["output_excel_path"])
            if output_dir:
                os.makedirs(output_dir, exist_ok=True)

            if final_failures_report.empty:
                final_failures_report = pd.DataFrame(columns=_FAILURE_COLUMNS)
            else:
                for column in _FAILURE_COLUMNS:
                    if column not in final_failures_report.columns:
                        final_failures_report[column] = ""

            errors_report = final_failures_report[
                final_failures_report["Severidad"] == "NO CUMPLE"
            ].copy()
            warnings_report = final_failures_report[
                final_failures_report["Severidad"] == "REVISAR"
            ].copy()

            records_analyzed = sum(rows_by_sheet.values())
            correct_records = sum(correct_by_sheet.values())
            summary_report = pd.DataFrame([
                {"Indicador": "Informes evaluados", "Resultado": ", ".join(report_types)},
                {"Indicador": "Archivos procesados", "Resultado": ", ".join(sorted(processed_files))},
                {"Indicador": "Año de revisión", "Resultado": f'{self.params["eval_start"]} - {self.params["eval_end"]}'},
                {"Indicador": "Fecha de ejecución", "Resultado": datetime.now().strftime("%Y-%m-%d %H:%M:%S")},
                {"Indicador": "Hojas procesadas", "Resultado": len(final_reports_by_sheet)},
                {"Indicador": "Registros analizados", "Resultado": records_analyzed},
                {"Indicador": "Total de errores", "Resultado": len(errors_report)},
                {"Indicador": "Total de advertencias", "Resultado": len(warnings_report)},
                {"Indicador": "Registros correctos", "Resultado": correct_records},
                {
                    "Indicador": "Porcentaje de cumplimiento",
                    "Resultado": round(correct_records / records_analyzed * 100, 2)
                    if records_analyzed else 0,
                },
            ])

            format_rows = []
            for segment in processed_segments:
                report_type = segment["Informe"]
                format_name = segment["Formato"]
                format_failures = final_failures_report[
                    (final_failures_report["Informe"] == report_type)
                    & (final_failures_report["Formato"] == format_name)
                ]
                sheet_name = segment["Hoja"]
                format_rows.append({
                    "Informe": report_type,
                    "Formato": format_name,
                    "Registros revisados": segment["Registros revisados"],
                    "Errores": int((format_failures["Severidad"] == "NO CUMPLE").sum()),
                    "Advertencias": int((format_failures["Severidad"] == "REVISAR").sum()),
                    "Registros correctos": correct_by_sheet.get(sheet_name, 0),
                })
            format_summary = pd.DataFrame(
                format_rows,
                columns=[
                    "Informe", "Formato", "Registros revisados", "Errores",
                    "Advertencias", "Registros correctos",
                ],
            )

            if final_failures_report.empty:
                field_summary = pd.DataFrame(
                    columns=["Informe", "Campo", "NO CUMPLE", "REVISAR", "Total hallazgos"]
                )
            else:
                field_summary = (
                    final_failures_report.groupby(
                        ["Informe", "Campo", "Severidad"], dropna=False
                    )
                    .size()
                    .unstack(fill_value=0)
                    .reset_index()
                )
                if "NO CUMPLE" not in field_summary.columns:
                    field_summary["NO CUMPLE"] = 0
                if "REVISAR" not in field_summary.columns:
                    field_summary["REVISAR"] = 0
                field_summary["Total hallazgos"] = (
                    field_summary["NO CUMPLE"] + field_summary["REVISAR"]
                )
                field_summary = field_summary.sort_values("Total hallazgos", ascending=False)

            with pd.ExcelWriter(self.params["output_excel_path"], engine="openpyxl") as writer:
                summary_report.to_excel(writer, sheet_name="Resumen", index=False)
                errors_report.to_excel(writer, sheet_name="Errores", index=False)
                warnings_report.to_excel(writer, sheet_name="Advertencias", index=False)
                format_summary.to_excel(writer, sheet_name="Detalle por formato", index=False)
                field_summary.to_excel(writer, sheet_name="Detalle por campo", index=False)
                for sheet_name, df_final in final_reports_by_sheet.items():
                    df_final.to_excel(writer, sheet_name=sheet_name, index=False)

                self.progress_signal.emit("🎨 Aplicando diseño y estilos openpyxl...", 0.95)
                style_all_excel_sheets(
                    writer.book,
                    val_cols_names=self.params["val_col_names"].values(),
                )

            self.progress_signal.emit("🎉 ¡Proceso completado de forma exitosa!", 1.0)
            self.finished_signal.emit(True, self.params["output_excel_path"])
        except PermissionError:
            self.finished_signal.emit(
                False,
                "⚠️ Error de Permisos: El archivo Excel de destino está abierto en otra aplicación.\n\n"
                "Por favor, cierre Excel y vuelva a ejecutar la auditoría.",
            )
        except Exception as e:
            self.finished_signal.emit(False, str(e))
