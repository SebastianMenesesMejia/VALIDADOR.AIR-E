"""Punto de entrada de la aplicación de escritorio del validador CREG."""

import argparse
import sys

from PyQt5.QtWidgets import QApplication

from lib.enums import CONSOLIDATED_MODE, SUPPORTED_REPORT_TYPES
from src.ui.main_window import AuditApp


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validador CREG de inventarios")
    parser.add_argument(
        "--mode",
        choices=[
            "consolidated",
            "individual",
            CONSOLIDATED_MODE,
            *SUPPORTED_REPORT_TYPES,
        ],
        default="consolidated",
        help="Modo de auditoría al abrir la aplicación.",
    )
    parser.add_argument("--report-type", help="Informe inicial en modo individual.")
    parser.add_argument("--source-root", help="Carpeta raíz inicial de fuentes CREG.")
    parser.add_argument("--output", help="Ruta inicial del Excel de salida.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None):
    args = parse_args(argv)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    window = AuditApp(
        initial_mode=args.mode if not args.report_type else None,
        initial_report_type=args.report_type,
        source_root=args.source_root,
        output_path=args.output,
    )
    window.showMaximized()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
