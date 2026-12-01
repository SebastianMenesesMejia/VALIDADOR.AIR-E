import unittest

import pandas as pd

from src.validations.val_iua_uniqueness import (
    IUAUniquenessParams,
    IUAUniquenessValidation,
)


class IUAUniquenessCrossReportTests(unittest.TestCase):
    def setUp(self):
        self.validator = IUAUniquenessValidation(name="Unicidad IUA")
        self.evaluated = pd.DataFrame([{
            "IUA ajustado": "1005202RN000",
            "Año_Evaluado": 6,
            "Fracción costo": 100,
        }])

    def params(self, reference=None):
        return IUAUniquenessParams(
            target_col="IUA ajustado",
            year_col="Año_Evaluado",
            fu_col=["FU", "Fracción costo"],
            is_cross_year=False,
            df_reference=reference,
        )

    def test_same_year_is_clean_without_other_report_reference(self):
        failures = self.validator.validate(self.evaluated, self.params())

        self.assertEqual(failures, [])

    def test_same_iua_in_another_report_of_same_year_is_detected(self):
        other_report = pd.DataFrame([{
            "IUA ajustado": "1005202RN000",
            "Año_Evaluado": 6,
            "Fracción costo": 100,
        }])

        failures = self.validator.validate(
            self.evaluated, self.params(reference=other_report)
        )

        self.assertEqual(len(failures), 1)
        self.assertIn("Se repite en el mismo año", failures[0].message)


if __name__ == "__main__":
    unittest.main()
