import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from lib.enums import Formats
from src.asset_inventories import UUCCCatalog
from src.validations.val_area_reconocida_correspondence import (
    AreaReconocidaCorrespondenceValidation,
    AreaReconocidaCorrespondenceValidationParams,
)
from src.validations.val_inva_fields import (
    InvaCrossFormatValidation,
    InvaCrossFormatValidationParams,
    InvaFieldsValidation,
    InvaFieldsValidationParams,
)
from lib.functions import normalize_reference_code
from src.workers.pipeline_worker import _add_reference_codes
from src.schema_validation import SchemaValidation
from src.validations.val_atomics import build_atomic_schema_params
from src.validations.val_uc_valida import UCValidaValidation, UCValidaValidationParams
from src.validations.val_iua_historical_existence_2 import (
    validate_asset_inventory_historical_existence,
)


class InvaFieldsValidationTests(unittest.TestCase):
    def setUp(self):
        self.data = pd.DataFrame([{
            "Tipo Inventario": "INVA",
            "Código proyecto": "1007",
            "IUA provisional": "1005202RN000",
            "IUS": "0052",
            "Porcentaje uso": "100",
            "RPP": "0.5",
            "Salinidad": "N",
            "Operación": "S",
            "Año salida operación": None,
            "Fracción costo": "100",
            "Tipo inversión": "III",
            "IUA ajustado": "1005202RN000",
            "Incluido en el plan de inversión aprobado": "1",
            "ActivoReconocido": "1",
            "Descripción soporte": "Acta de puesta en operación",
            "STR construcción": "*N*",
            "Año entrada operación": "2027",
            "Año real entrada operación": "2026",
            "__RAW_NUMERIC__Porcentaje uso": True,
            "__RAW_NUMERIC__RPP": True,
            "__RAW_NUMERIC__Fracción costo": True,
            "__RAW_NUMERIC__Incluido en el plan de inversión aprobado": True,
            "__RAW_NUMERIC__ActivoReconocido": True,
            "__RAW_NUMERIC__Año entrada operación": True,
            "__RAW_NUMERIC__Año real entrada operación": True,
        }])
        self.validator = InvaFieldsValidation()
        self.params = InvaFieldsValidationParams(
            current_format=Formats.formato4_UC_transformadores,
            evaluation_year=2026,
        )

    def test_valid_record_has_no_failures(self):
        failures = self.validator.validate(self.data, self.params)
        self.assertEqual(failures, [])

    def test_rejects_bad_type_iua_percentage_and_future_real_year(self):
        invalid = self.data.copy()
        invalid.loc[0, "Tipo Inventario"] = " INVA "
        invalid.loc[0, "IUA provisional"] = "2005202RN000"
        invalid.loc[0, "Porcentaje uso"] = "0"
        invalid.loc[0, "Año real entrada operación"] = "2027"

        failures = self.validator.validate(invalid, self.params)
        failed_fields = {failure.field_name for failure in failures}

        self.assertTrue({
            "Tipo Inventario",
            "IUA provisional",
            "Porcentaje uso",
            "Año real entrada operación",
        }.issubset(failed_fields))

    def test_accepts_historical_year_when_asset_is_operating(self):
        data = self.data.copy()
        data.loc[0, "Año real entrada operación"] = "2025"

        failures = self.validator.validate(data, self.params)

        self.assertFalse(any(
            failure.field_name == "Año real entrada operación"
            for failure in failures
        ))

    def test_description_support_is_not_required_for_every_record(self):
        data = self.data.copy()
        data.loc[0, "Descripción soporte"] = None

        failures = self.validator.validate(data, self.params)

        self.assertFalse(any(
            failure.field_name == "Descripción soporte"
            for failure in failures
        ))

    def test_real_year_is_required_only_when_asset_is_operating(self):
        data = self.data.copy()
        data.loc[0, "Año real entrada operación"] = None

        failures = self.validator.validate(data, self.params)

        self.assertTrue(any(
            failure.field_name == "Año real entrada operación"
            for failure in failures
        ))

        data.loc[0, "Operación"] = "N"
        failures = self.validator.validate(data, self.params)
        self.assertFalse(any(
            failure.field_name == "Año real entrada operación"
            for failure in failures
        ))

    def test_missing_required_column_is_not_silently_skipped(self):
        data = pd.DataFrame([{"Código proyecto": "1007"}])

        with self.assertRaisesRegex(ValueError, "Tipo Inventario"):
            self.validator.validate(data, self.params)

    def test_empty_inventory_type_does_not_crash_binary_checks(self):
        data = self.data.copy()
        data.loc[0, "Tipo Inventario"] = pd.NA

        failures = self.validator.validate(data, self.params)

        self.assertTrue(any(
            failure.field_name == "Tipo Inventario" for failure in failures
        ))

    def test_rejects_year_stored_as_text(self):
        invalid = self.data.copy()
        invalid.loc[0, "__RAW_NUMERIC__Año real entrada operación"] = False

        failures = self.validator.validate(invalid, self.params)

        self.assertTrue(any(
            failure.field_name == "Año real entrada operación"
            and "original de Excel es texto" in failure.message
            for failure in failures
        ))

    def test_accepts_empty_rpp(self):
        data = self.data.copy()
        data.loc[0, "RPP"] = None

        failures = self.validator.validate(data, self.params)

        self.assertFalse(any(failure.field_name == "RPP" for failure in failures))

    def test_generic_schema_accepts_decimal_rpp_and_coded_str_for_inva(self):
        data = pd.DataFrame([{
            "RPP": 0.5,
            "STR construcción": "*N*",
        }])
        params = build_atomic_schema_params(
            data.columns.to_list(),
            {
                "report_type": "INVA",
                "current_format": Formats.formato4_UC_transformadores,
            },
        )

        failures = SchemaValidation().validate(data, params)

        self.assertEqual(failures, [])

    def test_generic_schema_allows_empty_rpp_for_inva(self):
        data = pd.DataFrame([{"RPP": None}])
        params = build_atomic_schema_params(
            data.columns.to_list(),
            {
                "report_type": "INVA",
                "current_format": Formats.formato4_UC_transformadores,
            },
        )

        failures = SchemaValidation().validate(data, params)

        self.assertEqual(failures, [])

    def test_generic_schema_leaves_inva_iua_requiredness_to_specific_rule(self):
        data = pd.DataFrame([{
            "IUA ajustado": None,
            "IUA provisional": None,
        }])
        params = build_atomic_schema_params(
            data.columns.to_list(),
            {
                "report_type": "INVA",
                "current_format": Formats.formato7_UC_lineas,
            },
        )

        failures = SchemaValidation().validate(data, params)

        self.assertEqual(failures, [])

    def test_format_11_uses_adjusted_iua_and_iul_without_provisional_iua(self):
        data = self.data.copy()
        data.loc[0, "IUA provisional"] = None
        data.loc[0, "IUA ajustado"] = "1005202RN0"
        data.loc[0, "IUL"] = "0673"
        params = InvaFieldsValidationParams(
            current_format=Formats.formato11_trafos_N1,
            evaluation_year=2026,
        )

        failures = self.validator.validate(data, params)

        self.assertEqual(failures, [])

    def test_format_9_does_not_require_absent_percentage_column(self):
        data = self.data.drop(columns=["Porcentaje uso"])
        params = InvaFieldsValidationParams(
            current_format=Formats.formato9_UC_equipos_SE,
            evaluation_year=2026,
        )

        self.assertEqual(self.validator.validate(data, params), [])


class InvaCrossFormatValidationTests(unittest.TestCase):
    def test_numeric_reference_codes_normalize_excel_number_values(self):
        references = {}
        _add_reference_codes(
            references,
            pd.DataFrame({"IUL": ["0012", 12.0]}),
            "IUL",
            "IUL_NUMERIC",
            numeric=True,
        )

        self.assertEqual(references["IUL_NUMERIC"], {"12"})

    def test_checks_references_to_basic_and_transformer_formats(self):
        df = pd.DataFrame([{
            "IUS": "9999",
            "IUA Transformador": "999999",
            "IUL Línea": "8888",
        }])
        validator = InvaCrossFormatValidation()
        params = InvaCrossFormatValidationParams(
            current_format=Formats.formato6_UC_SE,
            reference_values={
                "IUS": {"0052"},
                "IUA_FORMATO4": {"1005202RN000"},
                "IUL": {"0673"},
            },
        )

        failures = validator.validate(df, params)

        self.assertEqual(
            {failure.field_name for failure in failures},
            {"IUS", "IUA Transformador", "IUL Línea"},
        )

    def test_numeric_n1_iul_matches_numeric_reference(self):
        df = pd.DataFrame([{"IUL": "673.0"}])
        params = InvaCrossFormatValidationParams(
            current_format=Formats.formato11_trafos_N1,
            reference_values={"IUL_NUMERIC": {"673"}},
        )

        failures = InvaCrossFormatValidation().validate(df, params)

        self.assertEqual(failures, [])
        self.assertEqual(normalize_reference_code("0673", numeric=True), "673")

    def test_skips_reference_check_when_catalog_is_unavailable(self):
        df = pd.DataFrame([{"IUS": "9999"}])
        validator = InvaCrossFormatValidation()
        params = InvaCrossFormatValidationParams(
            current_format=Formats.formato4_UC_transformadores,
            reference_values={},
        )

        failures = validator.validate(df, params)

        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0].field_name, "IUS")
        self.assertEqual(failures[0].severity.value, "REVISAR")
        self.assertIn("no hay referencias disponibles", failures[0].message)

    def test_missing_uucc_catalog_is_reported_as_warning(self):
        data = pd.DataFrame([{
            "Unidad Constructiva": "N1ABC1",
            "Área reconocida": 15,
        }])
        with tempfile.TemporaryDirectory() as temporary_directory:
            catalog = UUCCCatalog(path=str(Path(temporary_directory) / "missing.xlsx"))
            uc_failures = UCValidaValidation().validate(
                data, UCValidaValidationParams(uucc_catalog=catalog)
            )
            area_failures = AreaReconocidaCorrespondenceValidation().validate(
                data,
                AreaReconocidaCorrespondenceValidationParams(uucc_catalog=catalog),
            )

        self.assertEqual(len(uc_failures), 1)
        self.assertEqual(uc_failures[0].severity.value, "REVISAR")
        self.assertEqual(len(area_failures), 1)
        self.assertEqual(area_failures[0].severity.value, "REVISAR")


class InvaHistoricalReferenceTests(unittest.TestCase):
    def test_missing_historical_period_is_warning_not_nonexistence_error(self):
        evaluated = pd.DataFrame({
            "IUA remplazado": ["replacement"],
            "Año_Evaluado": [6],
        })
        sources = SimpleNamespace(inva={}, bra0={})

        failures = validate_asset_inventory_historical_existence(
            inventories_source=sources,
            format=Formats.formato11_trafos_N1,
            year_idx=6,
            h_start_year=2026,
            h_end_year=2026,
            df_evaluated_AI=evaluated,
            eval_iua_candidates=["IUA remplazado"],
            hist_iua_candidates=["IUA"],
            rule_name="IUA remplazado en BRA0 o INVA",
        )

        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0].severity.value, "REVISAR")
        self.assertIn("no hay datos históricos disponibles", failures[0].message)

    def test_missing_iua_stays_error_when_historical_data_is_available(self):
        class HistoricalInventory:
            def get_data(self, _format):
                return pd.DataFrame({"IUA": ["existing"], "Operación": ["S"]})

        evaluated = pd.DataFrame({
            "IUA remplazado": ["replacement"],
            "Año_Evaluado": [6],
        })
        sources = SimpleNamespace(inva={5: HistoricalInventory()}, bra0={})

        failures = validate_asset_inventory_historical_existence(
            inventories_source=sources,
            format=Formats.formato11_trafos_N1,
            year_idx=6,
            h_start_year=2021,
            h_end_year=2025,
            df_evaluated_AI=evaluated,
            eval_iua_candidates=["IUA remplazado"],
            hist_iua_candidates=["IUA"],
            rule_name="IUA remplazado en BRA0 o INVA",
        )

        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0].severity.value, "NO CUMPLE")


if __name__ == "__main__":
    unittest.main()
