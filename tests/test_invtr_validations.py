import unittest

import pandas as pd

from lib.enums import Formats
from src.config_validations import VALIDATIONS_REGISTRY
from src.validations.val_invtr_fields import (
    InvtrFieldsValidation,
    InvtrFieldsValidationParams,
)


class InvtrFieldsValidationTests(unittest.TestCase):
    def setUp(self):
        self.validator = InvtrFieldsValidation()

    @staticmethod
    def _base_row(**overrides):
        row = {
            "IUA ajustado": "2005202RN000",
            "Incluido en el plan de inversión aprobado": 1,
            "Activo Construido y en Operación": 1,
            "Causa de la no ejecución de la inversión": None,
        }
        row.update(overrides)
        return pd.DataFrame([row])

    @staticmethod
    def _params(current_format=Formats.formato7_UC_lineas, **overrides):
        values = {
            "current_format": current_format,
            "evaluation_year": 2026,
            "deviation_causes": {"Obra no ejecutada"},
            "inva_plan_iuas": set(),
            "brafo_iuas": set(),
        }
        values.update(overrides)
        return InvtrFieldsValidationParams(**values)

    def test_registry_includes_invtr_rules(self):
        self.assertIn("INVTR", VALIDATIONS_REGISTRY)
        self.assertIn("invtr_fields", VALIDATIONS_REGISTRY["INVTR"])
        self.assertIn("invtr_cross_format", VALIDATIONS_REGISTRY["INVTR"])

    def test_valid_record_has_no_failures(self):
        failures = self.validator.validate(
            self._base_row(),
            self._params(
                inva_plan_iuas={"2005202RN000"},
                brafo_iuas={"2005202RN000"},
            ),
        )

        self.assertEqual(failures, [])

    def test_rejects_non_binary_flags_and_requires_cause_when_not_built(self):
        data = self._base_row(
            **{
                "Incluido en el plan de inversión aprobado": "S",
                "Activo Construido y en Operación": 0,
                "Causa de la no ejecución de la inversión": "No listada",
            }
        )

        failures = self.validator.validate(data, self._params())
        failed_fields = {failure.field_name for failure in failures}

        self.assertIn("Incluido en el plan de inversión aprobado", failed_fields)
        self.assertIn(
            "Causa de la no ejecución de la inversión", failed_fields
        )

    def test_requires_valid_deviation_cause(self):
        data = self._base_row(**{
            "Activo Construido y en Operación": 0,
            "Causa de la no ejecución de la inversión": "Causa no prevista",
        })

        failures = self.validator.validate(data, self._params())
        self.assertTrue(any(
            failure.field_name == "Causa de la no ejecución de la inversión"
            and "no corresponde a una causa" in failure.message
            for failure in failures
        ))

    def test_iua_element_prefix_uses_nine_characters_for_n234(self):
        data = self._base_row(**{"IUA elemento": "9995202RN001"})

        failures = self.validator.validate(data, self._params())

        self.assertTrue(any(
            failure.field_name == "IUA elemento"
            and "primeros 9 caracteres" in failure.message
            for failure in failures
        ))

    def test_iua_element_prefix_uses_first_block_for_n1(self):
        data = self._base_row(**{
            "IUA ajustado": "2005202RN0",
            "IUA elemento": "9995202RN0",
        })

        failures = self.validator.validate(
            data,
            self._params(current_format=Formats.formato12_redes_N1),
        )

        self.assertTrue(any(
            failure.field_name == "IUA elemento"
            and "primeros 4 caracteres" in failure.message
            for failure in failures
        ))

    def test_cross_checks_plan_iua_against_inva_and_replacement_against_brafo(self):
        data = self._base_row(**{
            "IUA remplazado": "3005202RN000",
            "Tipo inversión": "III",
        })

        failures = self.validator.validate(
            data,
            self._params(
                inva_plan_iuas={"1005202RN000"},
                brafo_iuas={"4005202RN000"},
            ),
        )
        failed_fields = {failure.field_name for failure in failures}

        self.assertIn("IUA ajustado", failed_fields)
        self.assertIn("IUA remplazado", failed_fields)


if __name__ == "__main__":
    unittest.main()
