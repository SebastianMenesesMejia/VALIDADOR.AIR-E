from enum import Enum

class AssetInventoryType(Enum):
	BRA0 = "BRA0"
	INVA = "INVA"
	INVTR = "INVTR"
	BRAFO = "BRAFO"


# Modo de ejecución que procesa los tres informes en una sola corrida.
CONSOLIDATED_MODE = "INVA+INVTR+BRAFO"
CONSOLIDATED_REPORT_TYPES = [
	AssetInventoryType.INVA.value,
	AssetInventoryType.INVTR.value,
	AssetInventoryType.BRAFO.value,
]
SUPPORTED_REPORT_TYPES = [
	AssetInventoryType.BRA0.value,
	AssetInventoryType.INVA.value,
	AssetInventoryType.INVTR.value,
	AssetInventoryType.BRAFO.value,
]

#   nombres de las hojas de cada formato
class Formats(Enum):
	formato4_UC_transformadores = 1
	formato5_UC_compensaciones = 2
	formato6_UC_SE = 3
	formato7_UC_lineas = 4
	formato8_UC_eq_linea = 5
	formato9_UC_equipos_SE = 6
	formato10_CC = 7
	formato11_trafos_N1 = 8
	formato12_redes_N1 = 9

class ValidationStates(Enum):
	CORRECTO = 'CUMPLE'
	INCORRECTO = 'NO CUMPLE'

class ValidationColumnNames(Enum):
	IUA_LENGTH = 'Longitud IUA'
	IUA_EXISTENCE = 'IUA Existe en BRA0 ó INVA'
	IUA_REEMPLAZADO_EXISTENCE = 'IUA Remplazado Existe en BRA0 ó INVA'
	IUA_UNIQUENESS = 'IUA Único (mismo año)'
	IUA_UNIQUENESS_DISTINCT_YEARS = 'IUA Único (otros años)'
	NON_EMPTY = 'Sin Vacíos Importantes'
	NON_EMPTY_DETAIL = 'Campos Vacíos Detectados'  # <-- NUEVO
	TIPO_INVERSION_IUA_REEMPLAZADO = 'Tipo Inversión vs IUA Remplazado'
	BAHIA_LINEA_TRANSFORMADOR_CONSISTENCY = 'Consistencia Bahías F6'

class InventoriesColumn(Enum):
	ACTIVO = ['Activo']
	ACTIVO_RECONOCIDO = ['ActivoReconocido']
	ANO = ['Año']
	ANO_ENTRADA_OPERACION = ['Año entrada operación']
	ANO_REAL_ENTRADA_OPERACION = ['Año real entrada operación']
	ANO_SALIDA_OPERACION = ['Año salida operación','Año salida operación.1']
	AR = ['AR']
	AREA_ESPECIAL = ['Área especial']
	AREA_RECONOCIDA = ['AreaReconocida', 'Área reconocida', 'ÁreaReconocida', 'Area reconocida']
	BRAFO = ['BRAFO']
	BRAFO_N2 = ['BRAFO N2']
	BRAFO_N3 = ['BRAFO N3']
	BRAFO_N4 = ['BRAFO N4']
	BRAFO_TNT = ['BRAFO TNT']
	CANTIDAD = ['Cantidad']
	CAPACIDAD = ['Capacidad']
	CODIGO_DANE = ['Código Dane']
	CODIGO_ELEMENTO = ['Código elemento']
	CODIGO_TRANSFORMADOR = ['Código transformador']
	COMPARTIDO_CON_ALUMBRADO_PUBLICO = ['Compartido con Alumbrado público']
	CR = ['CR']
	DESCRIPCION_UC = ['Descripción UC', 'Descripcion UC', 'Descripción de la UC', 'Descripcion de la UC', 'Descripción', 'Descripcion']
	FACTOR_SECUNDARIO = ['FactorSecundario']
	FACTOR_TERCIARIO = ['FactorTerciario']
	FRACCION_COSTO = ['FU', 'Fracción costo']
	GRUPO_CALIDAD = ['Grupo calidad']
	INCLUIDO_EN_EL_PLAN_DE_INVERSION = ['Incluido en el plan de inversión']
	INCLUIDO_EN_EL_PLAN_DE_INVERSION_APROBADO = ['Incluido en el plan de inversión aprobado']
	IUA = ['IUA ajustado', 'IUA']
	IUA_ELEMENTO = ['IUA elemento']
	IUA_PROVISIONAL = ['IUA provisional']
	IUA_REEMPLAZADO = ['IUA remplazado', 'IUA reemplazado', 'IUA Remplazado', 'IUA Reemplazado']
	IUA_TRANSFORMADOR = ['IUA Transformador', 'UIA Transformador', 'IUA transformador', 'UIA transformador', 'IUA_Transformador', 'UIA_Transformador']
	IUL = ['IUL']
	IUL_LINEA = ['IUL Línea', 'IUL Linea', 'IUL línea', 'IUL linea', 'IUL_Línea', 'IUL_Linea']
	IUS = ['IUS']
	LATITUD = ['Latitud']
	LONGITUD = ['Longitud']
	MES_REAL_ENTRADA_OPERACION = ['Mes real entrada operación']
	NIVEL_ALTA = ['Nivel alta']
	NIVEL_BAJA_1 = ['Nivel baja 1']
	NIVEL_BAJA_2 = ['Nivel baja 2']
	NIVEL_BAJA_3 = ['Nivel baja 3']
	NUMERO_DE_CONDUCTORES = ['Numero de conductores', 'Cantidad de conductores']
	NUMERO_DE_FASES = ['Número de fases']
	OBSERVACIONES = ['Observaciones']
	OPERACION = ['Operación']
	PORCENTAJE_USO = ['Porcentaje de uso', 'PU']
	POTENCIA_BAJA_1 = ['Potencia baja 1']
	POTENCIA_BAJA_2 = ['Potencia baja 2']
	POTENCIA_BAJA_3 = ['Potencia baja 3']
	RCBIAFO = ['RCBIAFO']
	RCBIAFO_N2 = ['RCBIAFO N2']
	RCBIAFO_N3 = ['RCBIAFO N3']
	RCBIAFO_N4 = ['RCBIAFO N4']
	RCBIAFO_TNT = ['RCBIAFO TNT']
	RCNAFO = ['RCNAFO']
	RCNAFO_N2 = ['RCNAFO N2']
	RCNAFO_N3 = ['RCNAFO N3']
	RCNAFO_N4 = ['RCNAFO N4']
	RCNAFO_TNT = ['RCNAFO TNT']
	RELACION_TRANSFORMACION = ['Relación Transformación', 'Relacion Transformacion', 'Relación de transformación', 'Relacion de transformacion']
	RPP = ['RPP']
	SALINIDAD = ['Salinidad']
	SOBREPUESTO = ['Sobrepuesto']
	STR_CONSTRUCCION = ['STR construcción']
	TIPO_ACTIVO_NUEVO = ['Tipo activo nuevo']
	TIPO_DE_RED = ['Tipo de red']
	TIPO_DE_REPOSICION = ['Tipo de reposición']
	TIPO_INVENTARIO = ['Tipo Inventario', 'Tipo de Inventario', 'Tipo inventario']
	TIPO_INVERSION = ['Tipo inversión', 'Tipo Inversión', 'Tipo inversion', 'Tipo Inversion']
	UBICACION = ['Ubicación']
	UC_ASIMILADA = ['UC asimilada']
	UC_ESPECIAL = ['UC especial']
	UNIDAD_CONSTRUCTIVA = ['Unidad Constructiva']

	@classmethod
	def reload_from_config(cls):
		"""Recarga los alias de columnas desde el archivo JSON columnas.json."""
		from lib.column_config import load_columns_config
		return load_columns_config()


# Clasificación de formatos por categorías técnicas
FORMATS_N1 = [
	Formats.formato11_trafos_N1.name,
	Formats.formato12_redes_N1.name
]

FORMATS_N234 = [
	Formats.formato4_UC_transformadores.name,
	Formats.formato5_UC_compensaciones.name,
	Formats.formato6_UC_SE.name,
	Formats.formato7_UC_lineas.name,
	Formats.formato8_UC_eq_linea.name,
	Formats.formato9_UC_equipos_SE.name,
	Formats.formato10_CC.name
]

BASE_YEAR = 2020

# Cargar configuración dinámica de alias desde columnas.json
try:
	from lib.column_config import load_columns_config
	load_columns_config()
except Exception:
	pass

