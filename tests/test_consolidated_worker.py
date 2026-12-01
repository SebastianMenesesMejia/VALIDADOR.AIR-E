import tempfile
import unittest
from pathlib import Path

import pandas as pd

from lib.enums import CONSOLIDATED_MODE, Formats
from lib.paths import DataPaths
from src.workers.pipeline_worker import PipelineWorker, _resolve_report_types


class ConsolidatedWorkerTests(unittest.TestCase):
    def test_resolves_consolidated_alias_and_preserves_order(self):
        self.assertEqual(
            _resolve_report_types({"report_types": CONSOLIDATED_MODE}),
            ["INVA", "INVTR", "BRAFO"],
        )
        self.assertEqual(
            _resolve_report_types({"report_type": "INVTR"}),
            ["INVTR"],
        )

    def test_single_run_generates_one_excel_for_three_reports(self):
        previous_root = DataPaths.ROOT
        try:
            with tempfile.TemporaryDirectory() as temporary_directory:
                source_root = Path(temporary_directory)
                format_name = Formats.formato4_UC_transformadores.name
                files = {
                    "INVA": source_root / "0. INVA" / "OR_INVA_Año6_Rev2.xlsx",
                    "INVTR": source_root / "0. INVTR" / "OR_INVTR_Año6_Rev2.xlsx",
                    "BRAFO": source_root / "0. BRAFO" / "OR_BRAFO_Año6_Rev2.xlsx",
                }
                for report_type, path in files.items():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    row = {
                        "IUA ajustado": "1005202RN000",
                        "Año": 2026,
                        "Año salida operación": 2026,
                        "Informe": report_type,
                    }
                    pd.DataFrame([row]).to_excel(
                        path, sheet_name=format_name, index=False
                    )

                output_path = source_root / "Reporte_Consolidado_INVA_INVTR_BRAFO.xlsx"
                worker = PipelineWorker({
                    "report_types": CONSOLIDATED_MODE,
                    "selected_formats": [Formats.formato4_UC_transformadores],
                    "selected_validations": {"years_consistency": True},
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
                for path in files.values():
                    self.assertTrue(path.is_file(), f"Se modificó la fuente {path}")

                with pd.ExcelFile(output_path) as report:
                    sheet_names = report.sheet_names
                    self.assertIn("Resumen", sheet_names)
                    self.assertIn("Errores", sheet_names)
                    self.assertIn("Advertencias", sheet_names)
                    self.assertIn("Detalle por formato", sheet_names)
                    self.assertIn("Detalle por campo", sheet_names)
                    for report_type in ("INVA", "INVTR", "BRAFO"):
                        self.assertTrue(
                            any(
                                sheet.startswith(f"{report_type}_formato4")
                                for sheet in sheet_names
                            ),
                            sheet_names,
                        )

                summary = pd.read_excel(output_path, sheet_name="Resumen")
                reports_value = summary.loc[
                    summary["Indicador"] == "Informes evaluados", "Resultado"
                ].iloc[0]
                self.assertEqual(reports_value, "INVA, INVTR, BRAFO")

                by_format = pd.read_excel(output_path, sheet_name="Detalle por formato")
                self.assertEqual(
                    set(by_format["Informe"]), {"INVA", "INVTR", "BRAFO"}
                )
        finally:
            DataPaths.set_root_path(previous_root)


if __name__ == "__main__":
    unittest.main()
