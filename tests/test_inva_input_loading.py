import tempfile
import unittest
from pathlib import Path

import pandas as pd

from lib.enums import Formats
from src.asset_inventories import AssetInventory
from src.config_validations import VALIDATIONS_REGISTRY
from src.workers.pipeline_worker import PipelineWorker


class TemporaryInventory(AssetInventory):
    def __init__(self, path):
        super().__init__()
        self.path = path

    def get_path(self):
        return str(self.path)


class InvaInputLoadingTests(unittest.TestCase):
    def test_inva_worker_generates_report_and_preserves_input(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source_root = Path(temporary_directory)
            input_path = source_root / "0. INVA" / "OR_INVA_Año6_Rev2.xlsx"
            input_path.parent.mkdir()
            output_path = source_root / "reporte.xlsx"
            row = {
                "Tipo Inventario": "INVA",
                "Código proyecto": "1007",
                "IUA provisional": "1005202RN000",
                "IUS": "0052",
                "Porcentaje uso": 100,
                "RPP": 0.5,
                "Salinidad": "N",
                "Operación": "S",
                "Tipo inversión": "III",
                "IUA ajustado": "1005202RN000",
                "Incluido en el plan de inversión aprobado": 1,
                "ActivoReconocido": 1,
                "Descripción soporte": "Acta de puesta en operación",
                "STR construcción": "*N*",
                "Año entrada operación": 2027,
                "Año real entrada operación": 2026,
            }
            pd.DataFrame([row]).to_excel(
                input_path,
                sheet_name=Formats.formato4_UC_transformadores.name,
                index=False,
            )
            input_before = input_path.read_bytes()
            worker = PipelineWorker({
                "report_type": "INVA",
                "selected_formats": [Formats.formato4_UC_transformadores],
                "selected_validations": {
                    rule_key: True
                    for rule_key in VALIDATIONS_REGISTRY["INVA"]
                },
                "selected_details": {},
                "val_col_names": {},
                "source_root_path": str(source_root),
                "uucc_file_path": "",
                "output_excel_path": str(output_path),
                "hist_start": 2026,
                "hist_end": 2026,
                "eval_start": 2026,
                "eval_end": 2026,
                "total_years": 1,
            })
            results = []
            worker.finished_signal.connect(
                lambda success, message: results.append((success, message))
            )

            worker.run()

            self.assertEqual(len(results), 1)
            self.assertTrue(results[0][0], results[0][1])
            self.assertTrue(output_path.is_file())
            self.assertEqual(input_path.read_bytes(), input_before)
            with pd.ExcelFile(output_path) as report:
                self.assertIn("Resumen", report.sheet_names)
                self.assertIn(Formats.formato4_UC_transformadores.name, report.sheet_names)
                self.assertIn("Errores", report.sheet_names)
                self.assertIn("Advertencias", report.sheet_names)
            errors = pd.read_excel(output_path, sheet_name="Errores")
            self.assertTrue(errors.empty, errors.to_string(index=False))

    def test_strict_read_reports_missing_sheet_and_does_not_cache_failure(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            workbook_path = Path(temporary_directory) / "inva.xlsx"
            pd.DataFrame({"Dato": [1]}).to_excel(
                workbook_path, sheet_name="Otra hoja", index=False
            )
            inventory = TemporaryInventory(workbook_path)

            self.assertTrue(inventory.get_data(Formats.formato4_UC_transformadores).empty)
            with self.assertRaisesRegex(ValueError, "formato4_UC_transformadores"):
                inventory.get_data(Formats.formato4_UC_transformadores, strict=True)

    def test_strict_read_loads_existing_sheet(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            workbook_path = Path(temporary_directory) / "inva.xlsx"
            pd.DataFrame({"Dato": ["valor"]}).to_excel(
                workbook_path,
                sheet_name=Formats.formato4_UC_transformadores.name,
                index=False,
            )
            inventory = TemporaryInventory(workbook_path)

            dataframe = inventory.get_data(
                Formats.formato4_UC_transformadores, strict=True
            )

            self.assertEqual(len(dataframe), 1)
            self.assertEqual(dataframe.iloc[0]["Dato"], "valor")


if __name__ == "__main__":
    unittest.main()
