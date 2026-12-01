import unittest

import pandas as pd

from lib.functions import standardize_columns


class StandardizeColumnsTests(unittest.TestCase):
    def test_integer_columns_preserve_empty_cells_and_cast_independently(self):
        source = pd.DataFrame({
            "Nivel baja 2": [None, "2"],
            "Tipo Inventario": ["INVA", "INVTR"],
        })

        result = standardize_columns(
            source,
            {},
            {"Nivel baja 2": "int", "Tipo Inventario": "str"},
        )

        self.assertEqual(str(result["Nivel baja 2"].dtype), "Int64")
        self.assertTrue(pd.isna(result.loc[0, "Nivel baja 2"]))
        self.assertEqual(result.loc[1, "Nivel baja 2"], 2)
        self.assertEqual(str(result["Tipo Inventario"].dtype), "string")

    def test_invalid_integer_column_does_not_prevent_other_columns_from_casting(self):
        source = pd.DataFrame({
            "Nivel baja 2": ["desconocido"],
            "Tipo Inventario": ["INVA"],
        })

        result = standardize_columns(
            source,
            {},
            {"Nivel baja 2": "int", "Tipo Inventario": "str"},
        )

        self.assertEqual(result.loc[0, "Nivel baja 2"], "desconocido")
        self.assertEqual(str(result["Tipo Inventario"].dtype), "string")


if __name__ == "__main__":
    unittest.main()
