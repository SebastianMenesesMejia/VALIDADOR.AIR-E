import os
from numbers import Number
import pandas as pd
from lib.enums import Formats, FORMATS_N1
from lib.paths import DataPaths
from dataclasses import dataclass, field
from lib.functions import standardize_columns
from lib.column_config import get_column_mapping


RAW_NUMERIC_TYPE_FIELDS = {
	"Año entrada operación",
	"Año real entrada operación",
	"Mes real entrada operación",
	"RPP",
	"Porcentaje uso",
	"Porcentaje de uso",
	"Fracción costo",
	"ActivoReconocido",
	"Incluido en el plan de inversión aprobado",
	"Activo Construido y en Operación",
	"Cantidad",
	"Capacidad",
	"CR",
	"PU",
	"FU",
	"Psn",
}


class AssetInventory:

	"""Clase base abstracta/conceptual para la gestión de inventarios de activos CREG.

	Encapsula el comportamiento común y centraliza el algoritmo fundamental de 
	lectura, estandarización y sanitización de estructuras de datos provenientes 
	de archivos Excel. Aplica el principio de inversión de dependencias y DRY 
	(Don't Repeat Yourself).

	Attributes:
		year (int): Periodo fiscal o anualidad cronológica a la que pertenece 
			el inventario. Por defecto 0.
	"""
	CUSTOM_YEAR_COLUMN_NAME = 'Año_Evaluado'

	def __init__(self, year: int = 0) -> None:
		"""Inicializa la instancia del inventario de activos asociando su anualidad.

		Args:
			year (int): Año fiscal asignado al registro de inventario.
		"""
		self.year = year
		self._data_cache: dict[str, pd.DataFrame] = {}

	def get_path(self) -> str:
		"""Recupera la ruta física del archivo en el sistema de almacenamiento.

		Debe ser sobreescrito por las subclases polimórficas para mapear los 
		directorios institucionales correctos.

		Returns:
			str: Ruta absoluta o relativa hacia el archivo de datos.
		"""
		return DataPaths.ROOT

	def get_type_schema(self, format: Formats) -> dict:
		"""Recupera el diccionario de tipado estricto (schema) para el formato actual.

		Permite la coerción nativa de tipos durante la fase de estandarización. 
		Por defecto retorna una estructura vacía si la subclase no lo implementa.

		Args:
			format (Formats): Miembro del Enum que identifica la pestaña técnica.

		Returns:
			dict: Esquema JSON mapeado como diccionario para validación de columnas.
		"""
		return {}
	
	def get_data(self, format: Formats, *, strict: bool = False) -> pd.DataFrame:
		"""Carga, estandariza y sanea la matriz de datos de una pestaña de Excel.

		Este método maestro centraliza la lectura física mediante Pandas, conserva
		el tipo original de las celdas necesario para validar campos numéricos,
		normaliza los valores a texto y ejecuta el mapeo de nombres regulatorios.
		También agrega trazabilidad del archivo y la fila original, y elimina
		colisiones de columnas duplicadas antes de guardar en caché.
		"""
		if format.name in self._data_cache and (
			not strict or not self._data_cache[format.name].empty
		):
			return self._data_cache[format.name].copy()

		column_mapping = get_column_mapping()

		try:
			df = pd.read_excel(
				self.get_path(), 
				sheet_name=format.name,
				dtype=object
			)
			raw_numeric_types = {
				column: df[column].map(
					lambda value: isinstance(value, Number) and not isinstance(value, bool)
				)
				for column in RAW_NUMERIC_TYPE_FIELDS
				if column in df.columns
			}
			df = df.apply(
				lambda column: column.map(
					lambda value: value if pd.isna(value) else str(value)
				)
			)
			
			# Estandarización lexicográfica y coerción de tipos estructurada por Schema
			df_std = standardize_columns(df, column_mapping, self.get_type_schema(format))
			for source_column, numeric_mask in raw_numeric_types.items():
				standard_column = column_mapping.get(source_column, source_column)
				df_std[f"__RAW_NUMERIC__{standard_column}"] = numeric_mask.to_numpy()
			
			# --- BLINDAJE ESTRUCTURAL CONTRA COLISIONES ---
			# Si la estandarización o el origen generan nombres idénticos (ej. dos columnas 'IUA ajustado'),
			# retenemos estrictamente la primera ocurrencia poblada eliminando el clon fantasma subyacente.
			if not df_std.columns.is_unique:
				df_std = df_std.loc[:, ~df_std.columns.duplicated(keep='first')]

			# Todo activo extraído sabrá de qué año fiscal proviene
			df_std[self.CUSTOM_YEAR_COLUMN_NAME] = self.year
			df_std["__SOURCE_FILE__"] = os.path.basename(self.get_path())
			df_std["__SOURCE_EXCEL_ROW__"] = range(2, len(df_std) + 2)

			self._data_cache[format.name] = df_std
			return df_std.copy()

		except Exception as e:
			message = (
				f"No se pudo leer la hoja '{format.name}' del archivo "
				f"'{self.get_path()}': {e}"
			)
			if strict:
				raise ValueError(message) from e
			print(f"Advertencia: {message}")
			return pd.DataFrame()

	def get_auxiliary_data(self, sheet_name: str, header_row: int | None = None) -> pd.DataFrame:
		"""Lee una hoja de referencia que no pertenece al Enum de formatos auditables.

		`header_row` permite indicar la fila (base 0) que contiene los encabezados,
		necesario para hojas como 'Causas desviación ejecución' donde la primera fila
		del libro está vacía.
		"""
		cache_key = f"__sheet__{sheet_name}__header__{header_row}"
		if cache_key in self._data_cache:
			return self._data_cache[cache_key].copy()
		try:
			df = pd.read_excel(
				self.get_path(),
				sheet_name=sheet_name,
				header=header_row,
				dtype=str,
			)
			df.columns = [str(column).strip() for column in df.columns]
			self._data_cache[cache_key] = df
			return df.copy()
		except Exception as exc:
			print(f"Advertencia: Error al leer hoja de referencia {sheet_name}: {exc}")
			return pd.DataFrame()

class BRA0(AssetInventory):
	"""Especialización polimórfica para la Base Regulada de Activos Inicial (BRA0).

	Representa el inventario de partida dictaminado por la regulación CREG para la 
	empresa distribuidora.
	"""

	def __init__(self, year: int = 0) -> None:
		"""Inicializa la instancia de la base inicial BRA0."""
		super().__init__(year)

	def get_path(self) -> str:
		"""Mapea dinámicamente la localización del archivo maestro constitutivo BRA0."""
		return DataPaths.get_bra0_file_path(self.year)

	def get_type_schema(self, format: Formats) -> dict:
		"""Retorna el esquema de tipos para BRA0. Al ser base inicial, se mantiene vacío."""
		if format.name in FORMATS_N1:
			return DataPaths.load_type_schema("Campos_INVA_N1.json")
		else:
			return DataPaths.load_type_schema("Campos_INVA_N234.json")

	
class INVA(AssetInventory):
	"""Especialización polimórfica para los Inventarios Anuales de Inversión (INVA).

	Agrupa las declaraciones históricas consecutivas de adiciones de activos reportadas 
	ante la Superintendencia de Servicios Públicos Domiciliarios y la CREG.
	"""

	def __init__(self, year: int = 0) -> None:
		"""Inicializa la instancia del registro histórico INVA."""
		super().__init__(year)

	def get_path(self) -> str:
		"""Calcula la localización del archivo físico INVA correspondiente a su anualidad."""
		return DataPaths.get_inva_file_path(self.year)

	def get_type_schema(self, format: Formats) -> dict:
		"""Retorna el esquema de tipos para INVA. Se gestiona de forma estándar."""
		if format.name in FORMATS_N1:
			return DataPaths.load_type_schema("Campos_INVA_N1.json")
		else:
			return DataPaths.load_type_schema("Campos_INVA_N234.json")



class INVTR(AssetInventory):
	"""Inventario de ejecución de inversiones (INVTR).

	Lee el libro propio del OR con formatos 4–12 y valida los campos definidos en
	las hojas `Campos INVTR N1` y `Campos INVTR N234` de la plantilla oficial.
	"""

	def __init__(self, year: int = 0) -> None:
		super().__init__(year)

	def get_path(self) -> str:
		return DataPaths.get_invtr_file_path(self.year)

	def get_type_schema(self, format: Formats) -> dict:
		if format.name in FORMATS_N1:
			return DataPaths.load_type_schema("Campos_INVTR_N1.json")
		return DataPaths.load_type_schema("Campos_INVTR_N234.json")


class BRAFO(AssetInventory):
	"""Especialización polimórfica para la Base de Activos Fuera de Operación (BRAFO).

	Representa el flujo objetivo bajo auditoría actual, el cual contiene las unidades 
	constructivas declaradas como dadas de baja del sistema de distribución.
	"""

	def __init__(self, year: int = 0) -> None:
		"""Inicializa la instancia del reporte operativo de exclusiones BRAFO."""
		super().__init__(year)

	def get_path(self) -> str:
		"""Resuelve la ruta del archivo de exclusiones BRAFO para el periodo bajo análisis."""
		return DataPaths.get_brafo_file_path(self.year)

	def get_type_schema(self, format: Formats) -> dict:
		"""Carga dinámicamente el esquema de validación JSON según el nivel de tensión.

		Implementa la discriminación de reglas de negocio para parsear campos de 
		manera diferenciada entre las categorías de redes N1 (Nivel 1) y N234 (Niveles 2, 3 y 4).

		Args:
			format (Formats): Formato que determina el contexto técnico de la pestaña.

		Returns:
			dict: Esquema lexicográfico estricto de tipos de datos extraído desde disco.
		"""
		if format.name in FORMATS_N1:
			return DataPaths.load_type_schema("Campos_BRAFO_N1.json")
		else:
			return DataPaths.load_type_schema("Campos_BRAFO_N234.json")


class UUCCCatalog:
	"""Gestor de acceso y cacheo para el Catálogo Maestro de Unidades Constructivas (UUCC)."""

	def __init__(self, path: str | None = None) -> None:
		self.path = path
		self._data_cache: pd.DataFrame | None = None

	def get_path(self) -> str:
		"""Retorna la ruta configurada para el archivo UUCC o la ruta por defecto."""
		return self.path if self.path else DataPaths.get_uucc_file_path()

	def get_data(self) -> pd.DataFrame:
		"""Carga y almacena en caché el contenido del archivo maestro de UUCC.
		
		Detecta automáticamente la primera pestaña que contenga las columnas de UUCC,
		o lee por defecto la primera hoja del libro.
		"""
		if self._data_cache is not None:
			return self._data_cache.copy()

		file_path = self.get_path()
		if not file_path or not os.path.exists(file_path):
			print(f"Advertencia: Archivo maestro UUCC no encontrado en la ruta: {file_path}")
			return pd.DataFrame()

		try:
			xls = pd.ExcelFile(file_path)
			target_sheet = 0
			# Busca la primera hoja que contenga columnas representativas de UUCC
			for sheet in xls.sheet_names:
				try:
					header_df = pd.read_excel(file_path, sheet_name=sheet, nrows=0)
					cols_clean = [str(c).strip().lower() for c in header_df.columns]
					if any("uucc" in c for c in cols_clean):
						target_sheet = sheet
						break
				except Exception:
					continue

			df = pd.read_excel(file_path, sheet_name=target_sheet, dtype=str)
			# Limpieza de encabezados
			df.columns = [str(c).strip() for c in df.columns]
			self._data_cache = df
			return self._data_cache.copy()

		except Exception as e:
			print(f"Advertencia: Error al leer catálogo maestro UUCC ({file_path}): {e}")
			return pd.DataFrame()


@dataclass
class AssetInventoriesCollection:
	"""Contenedor estructurado para los inventarios CREG y fuentes maestras."""
	brafo: dict[int, BRAFO]
	inva: dict[int, INVA]
	bra0: dict[int, BRA0]
	uucc: UUCCCatalog = field(default_factory=UUCCCatalog)
	invtr: dict[int, INVTR] = field(default_factory=dict)


def get_sources_registry(start_year: int = 0, end_year: int = 5, uucc_path: str | None = None) -> AssetInventoriesCollection:
	return AssetInventoriesCollection(
		bra0={0: BRA0(0)} if start_year <= 0 else {},
		inva={year: INVA(year) for year in range(max(start_year, 1), end_year + 1)},
		brafo={year: BRAFO(year) for year in range(max(start_year, 1), end_year + 1)},
		uucc=UUCCCatalog(uucc_path),
		invtr={year: INVTR(year) for year in range(max(start_year, 1), end_year + 1)},
	)
	
