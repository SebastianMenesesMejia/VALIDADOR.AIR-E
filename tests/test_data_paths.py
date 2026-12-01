import tempfile
import unittest
from pathlib import Path

from lib.paths import DataPaths


class DataPathsTests(unittest.TestCase):
    def test_resolves_inventory_with_numbered_filename_prefix(self):
        previous_root = DataPaths.ROOT
        try:
            with tempfile.TemporaryDirectory() as temporary_directory:
                root = Path(temporary_directory)
                expected = root / "1. OR_INVA_Año6_Rev2.xlsx"
                expected.touch()
                DataPaths.set_root_path(str(root))

                resolved = Path(DataPaths.get_inva_file_path(6))

                self.assertEqual(resolved, expected)
        finally:
            DataPaths.set_root_path(previous_root)

    def test_resolves_invtr_and_brafo_with_numbered_filename_prefix(self):
        previous_root = DataPaths.ROOT
        try:
            with tempfile.TemporaryDirectory() as temporary_directory:
                root = Path(temporary_directory)
                invtr = root / "2. OR_INVTR_Año6_Rev2.xlsx"
                brafo = root / "3. OR_BRAFO_Año6_Rev2.xlsx"
                invtr.touch()
                brafo.touch()
                DataPaths.set_root_path(str(root))

                self.assertEqual(Path(DataPaths.get_invtr_file_path(6)), invtr)
                self.assertEqual(Path(DataPaths.get_brafo_file_path(6)), brafo)
        finally:
            DataPaths.set_root_path(previous_root)

    def test_rejects_ambiguous_prefixed_inventory_files(self):
        previous_root = DataPaths.ROOT
        try:
            with tempfile.TemporaryDirectory() as temporary_directory:
                root = Path(temporary_directory)
                (root / "1. OR_INVA_Año6_Rev2.xlsx").touch()
                (root / "2. OR_INVA_Año6_Rev2.xlsx").touch()
                DataPaths.set_root_path(str(root))

                with self.assertRaisesRegex(ValueError, "varios archivos"):
                    DataPaths.get_inva_file_path(6)
        finally:
            DataPaths.set_root_path(previous_root)


if __name__ == "__main__":
    unittest.main()
