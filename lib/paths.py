import os
import sys
import json
import shutil
from pathlib import Path

# Obtener la ruta raíz del proyecto de forma dinámica
BASE_DIR = Path(__file__).resolve().parent.parent

class DataPaths:
	
	# Dejar una ruta por defecto por si acaso, pero ahora es mutable
	ROOT = str(BASE_DIR)

	REPORT_DIR_NAMES = {
		'BRA0': 'BRA0',
		'INVA': 'INVA',
		'INVTR': 'INVTR',
		'BRAFO': 'BRAFO',
	}
	
	@classmethod
	def set_root_path(cls, new_root: str):
		"""Actualiza dinámicamente la raíz y todas sus subcarpetas asociadas."""
		cls.ROOT = new_root

	@classmethod
	def get_config_dir(cls) -> Path:
		"""Retorna la ruta hacia la carpeta config editable por el usuario.
		
		Si la aplicación corre compilada (.exe / PyInstaller), prioriza la carpeta
		'config' ubicada junto al archivo ejecutable para que el usuario pueda editar
		los archivos JSON sin necesidad de recompilar.
		"""
		if getattr(sys, 'frozen', False):
			exe_dir = Path(sys.executable).resolve().parent
			config_dir = exe_dir / "config"
			config_dir.mkdir(parents=True, exist_ok=True)
			cls.ensure_config_files_exist(config_dir)
			return config_dir
		
		config_dir = BASE_DIR / "config"
		config_dir.mkdir(parents=True, exist_ok=True)
		return config_dir

	@classmethod
	def get_columns_config_path(cls) -> str:
		"""Retorna la ruta absoluta al archivo de configuración de columnas JSON."""
		return str(cls.get_config_dir() / "columnas.json")

	@classmethod
	def ensure_config_files_exist(cls, target_dir: Path):
		"""Copia archivos de configuración base si no existen en la carpeta destino."""
		source_config = BASE_DIR / "config"
		if not source_config.exists() and hasattr(sys, '_MEIPASS'):
			source_config = Path(sys._MEIPASS) / "config"

		if source_config.exists() and source_config != target_dir:
			for item in source_config.glob("*.json"):
				target_file = target_dir / item.name
				if not target_file.exists():
					try:
						shutil.copy2(item, target_file)
					except Exception:
						pass

	# Propiedades dinámicas utilizando @property junto con @classmethod
	@classmethod
	def get_bra0_dir(cls) -> str:
		return os.path.join(cls.ROOT, '0. BRA0')

	@classmethod
	def get_inva_dir(cls) -> str:
		return os.path.join(cls.ROOT, '0. INVA')

	@classmethod
	def get_invtr_dir(cls) -> str:
		return os.path.join(cls.ROOT, '0. INVTR')

	@classmethod
	def get_brafo_dir(cls) -> str:
		return os.path.join(cls.ROOT, '0. BRAFO')
	
	@staticmethod
	def get_bra0_file_path(index: int) -> str:
		filename = f'OR_BRA0_Año{index}.xlsx'
		return DataPaths._resolve_inventory_file(DataPaths.get_bra0_dir(), filename)
	
	@staticmethod
	def get_inva_file_path(index: int) -> str:
		filename = f'OR_INVA_Año{index}_Rev2.xlsx'
		return DataPaths._resolve_inventory_file(DataPaths.get_inva_dir(), filename)

	@staticmethod
	def get_invtr_file_path(index: int) -> str:
		filename = f'OR_INVTR_Año{index}_Rev2.xlsx'
		return DataPaths._resolve_inventory_file(DataPaths.get_invtr_dir(), filename)

	@staticmethod
	def get_brafo_file_path(index: int) -> str:
		filename = f'OR_BRAFO_Año{index}_Rev2.xlsx'
		return DataPaths._resolve_inventory_file(DataPaths.get_brafo_dir(), filename)

	@classmethod
	def get_report_dir(cls, report_type: str, root: str | None = None) -> str:
		"""Devuelve la subcarpeta oficial de un informe dentro de una raíz dada."""
		code = str(report_type or '').strip().upper()
		if code == 'INVRT':
			code = 'INVTR'
		folder_name = cls.REPORT_DIR_NAMES.get(code)
		if not folder_name:
			return root or cls.ROOT
		return os.path.join(root or cls.ROOT, f'0. {folder_name}')

	@staticmethod
	def find_inventory_file(
		report_type: str,
		root: str | None = None,
		index: int | None = None,
	) -> str:
		"""Localiza un libro de inventario por informe, sin depender del año ni del prefijo.

		Primero intenta la resolución estricta por año si se indica ``index``;
		después busca cualquier libro ``OR_<INFORME>_Año*.xlsx`` en la carpeta
		oficial y en la raíz. Esto permite detectar los libros que vienen con
		prefijos numéricos (`1.`, `2.`, `3.`) directamente en la carpeta fuente.
		"""
		code = str(report_type or '').strip().upper()
		if code == 'INVRT':
			code = 'INVTR'

		if index is not None:
			builders = {
				'BRA0': DataPaths.get_bra0_file_path,
				'INVA': DataPaths.get_inva_file_path,
				'INVTR': DataPaths.get_invtr_file_path,
				'BRAFO': DataPaths.get_brafo_file_path,
			}
			builder = builders.get(code)
			if builder:
				previous_root = DataPaths.ROOT
				try:
					if root:
						DataPaths.set_root_path(root)
					candidate = builder(index)
					if os.path.isfile(candidate):
						return candidate
				finally:
					if root:
						DataPaths.set_root_path(previous_root)

		base_root = root or DataPaths.ROOT
		preferred_dir = DataPaths.get_report_dir(code, base_root)
		pattern = f'*OR_{code}_Año*.xlsx'
		for directory in dict.fromkeys([preferred_dir, base_root]):
			matches = sorted(
				match
				for match in Path(directory).glob(pattern)
				if not match.name.startswith('~$')
			)
			if matches:
				return str(matches[-1])
		return ''

	@staticmethod
	def discover_source_root(start: str | None = None) -> str:
		"""Busca entre la carpeta actual y sus padres la raíz con los 3 libros."""
		start_path = Path(start or BASE_DIR).resolve()
		known_folders = (
			'FORMATOS INVA, INVRT, BRAFO',
			'FORMATOS INVA, INVTR, BRAFO',
			'Fuentes CREG',
		)

		candidates: list[str] = []
		for base in [start_path, *list(start_path.parents)[:5]]:
			candidates.append(str(base))
			for folder_name in known_folders:
				candidates.append(str(base / folder_name))

		for candidate in dict.fromkeys(candidates):
			if not os.path.isdir(candidate):
				continue
			found = [
				DataPaths.find_inventory_file(report_type, root=candidate)
				for report_type in ('INVA', 'INVTR', 'BRAFO')
			]
			if all(found):
				return candidate
		return ''

	@staticmethod
	def _resolve_inventory_file(preferred_dir: str, filename: str) -> str:
		"""Acepta la estructura institucional y también libros puestos directamente en ROOT."""
		directories = [preferred_dir, DataPaths.ROOT]
		for directory in dict.fromkeys(directories):
			direct_path = os.path.join(directory, filename)
			if os.path.isfile(direct_path):
				return direct_path

			if not os.path.isdir(directory):
				continue
			matches = sorted(
				match
				for match in Path(directory).glob(f"*{filename}")
				if not match.name.startswith("~$")
			)
			if len(matches) > 1:
				raise ValueError(
					f"Hay varios archivos que coinciden con '{filename}' en '{directory}': "
					+ ", ".join(str(match) for match in matches)
				)
			if matches:
				return str(matches[0])

		return os.path.join(preferred_dir, filename)
	
	@classmethod
	def get_uucc_file_path(cls) -> str:
		return os.path.join(cls.ROOT, 'UUCC.xlsx')
	
	@classmethod
	def load_type_schema(cls, filename: str) -> dict:
		config_dir = cls.get_config_dir()
		ruta_json = config_dir / filename
		if not ruta_json.exists():
			fallback = BASE_DIR / "config" / filename
			if fallback.exists():
				ruta_json = fallback
		with open(ruta_json, "r", encoding="utf-8") as f:
			return json.load(f)
