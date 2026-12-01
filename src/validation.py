import pandas as pd
import numpy as np
from tqdm import tqdm
from lib.enums import Formats, ValidationStates, ValidationColumnNames
from src.asset_inventories import AssetInventoriesCollection


#--------------------------------------------------------------------------
# Validación de IUA ajustado (Longitud Sintáctica)
#--------------------------------------------------------------------------
def val_iua_length(
	df: pd.DataFrame,
	iua_column_name: str = 'IUA ajustado',
	target_length: int = 12,
	val_column_name: str = 'IUA ajustado (estado longitud)',
	true_state_value: any = ValidationStates.CORRECTO.value,
	false_state_value: any = ValidationStates.INCORRECTO.value
) -> pd.Series:
	"""Valida que los identificadores IUA posean una longitud exacta de caracteres.

	Esta función evalúa de manera sintáctica cada registro basándose en las
	restricciones normativas de la categoría técnica asignada (N1 o N234).

	Args:
		df (pd.DataFrame): Matriz unificada de activos sobre la cual se inyectará
			el resultado.
		iua_column_name (str): Nombre de la columna que contiene los códigos
			identificadores a evaluar. Por defecto 'IUA ajustado'.
		target_length (int): Cantidad exacta de caracteres permitida (ej. 10 para
			N1 o 12 para N234). Por defecto 12.
		val_column_name (str): Nombre de la columna destino donde se escribirá el
			resultado. Por defecto 'IUA ajustado (estado longitud)'.
		true_state_value (any): Valor asignado si cumple la longitud. Por defecto
			ValidationStates.CORRECTO.value.
		false_state_value (any): Valor asignado si no cumple la longitud. Por
			defecto ValidationStates.INCORRECTO.value.

	Returns:
		pd.Series: Vector de Pandas con los estados de auditoría de longitud
			asignados fila por fila.
	"""
	# Extracción directa de la Serie de datos original
	raw_column = df[iua_column_name]

	# Ejecución vectorizada: Compara el largo del string limpio contra el objetivo
	df[val_column_name] = np.where(
		raw_column.astype(str).str.strip().str.len() == target_length,
		true_state_value,
		false_state_value
	)

	return df[val_column_name]


#--------------------------------------------------------------------------
# Validación de Existencia Histórica Cruzada (Base Unidimensional)
#--------------------------------------------------------------------------
def validate_iua_existence(
	df_to_validate: pd.DataFrame,
	df_reference: pd.DataFrame,
	iua_column_name: str = 'IUA ajustado',
	target_correct_value: any = ValidationStates.CORRECTO.value,
	target_incorrect_value: any = ValidationStates.INCORRECTO.value,
	clean_strings: bool = True
) -> pd.Series:
	"""Valida la presencia de códigos IUA dentro de una matriz histórica de referencia.

	Efectúa una búsqueda cruzada indexada. Garantiza la preservación estricta
	del índice original de Pandas (`df_to_validate.index`) para evitar desajustes
	o la aparición de valores nulos (NaN) al realizar asignaciones parciales mediante máscaras.

	Args:
		df_to_validate (pd.DataFrame): Sub-matriz de registros filtrados cuya
			existencia aún no ha sido demostrada.
		df_reference (pd.DataFrame): Matriz histórica de contraste (archivo BRA0
			o INVA de anualidades previas).
		iua_column_name (str): Nombre del campo identificador único en ambos DataFrames.
			Por defecto 'IUA ajustado'.
		target_correct_value (any): Estado de auditoría asignado si hay coincidencia.
			Por defecto ValidationStates.CORRECTO.value.
		target_incorrect_value (any): Estado de auditoría asignado si no se encuentra.
			Por defecto ValidationStates.INCORRECTO.value.
		clean_strings (bool): Bandera que fuerza la eliminación de espacios y la
			remoción de sufijos flotantes (.0) generados por Excel. Por defecto True.

	Returns:
		pd.Series: Vector indexado alineado con df_to_validate, conteniendo los
			estados resultantes de la búsqueda cruzada.

	Raises:
		KeyError: Si la columna especificada no se encuentra en alguno de los dos
			DataFrames proporcionados.
	"""
	if iua_column_name not in df_to_validate.columns or iua_column_name not in df_reference.columns:
		raise KeyError(f"La columna '{iua_column_name}' debe existir en ambos DataFrames.")
		
	# Extracción de vectores primarios de datos
	s_validate = df_to_validate[iua_column_name]
	s_reference = df_reference[iua_column_name]
	
	if clean_strings:
		# Sanitización estricta: Se fuerza a string, se quitan espacios y se eliminan
		# residuos flotantes coercitivos de Excel (ej. '1024.0' pasa a ser '1024')
		s_validate = s_validate.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
		s_reference = s_reference.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
		
	# Evaluación cruzada mediante mapeo lógico optimizado (.isin)
	is_present = s_validate.isin(s_reference)
	
	# Construcción de la Serie de salida manteniendo exactamente el mismo índice de origen
	result_array = np.where(is_present, target_correct_value, target_incorrect_value)
	
	return pd.Series(result_array, index=df_to_validate.index)


def validate_asset_inventory_historical_existence(
	inventories_source: AssetInventoriesCollection,
	format: Formats,
	year: int,
	column_mapping: dict,
	df_evaluated_AI: pd.DataFrame = None,
	iua_column_name: str = 'IUA ajustado',
	op_column_name: str = 'Operación',
	val_column_name: str = 'IUA ajustado en BRA0 o INVA',
	correct_val: any = ValidationStates.CORRECTO.value,
	incorrect_val: any = ValidationStates.INCORRECTO.value
) -> pd.DataFrame:
	"""Ejecuta una auditoría retrospectiva de inventarios para una anualidad aislada.

	Recorre de forma inversa (desde el año actual hacia el pasado) los inventarios
	históricos unificados (`BRA0` e `INVA`), buscando coincidencias para los registros
	que continúan en estado incorrecto. Filtra las referencias según la columna 'Operación'.

	Args:
		inventories_source (AssetInventoriesCollection): Repositorio polimórfico vivo
			que aloja los accesos a los objetos de datos físicos.
		format (Formats): Miembro del Enum que determina el formulario técnico a auditar.
			year (int): Índice cronológico del periodo BRAFO bajo análisis.
		column_mapping (dict): Mapeo conceptual heredado para la estandarización de campos.
		df_evaluated_AI (pd.DataFrame, opcional): Fragmento temporal del año evaluado.
			Si es None, se lee del repositorio automáticamente. Por defecto None.
		iua_column_name (str): Nombre de la columna del identificador. Por defecto 'IUA ajustado'.
		val_column_name (str): Nombre de la columna de resultado histórico.
			Por defecto 'IUA ajustado en BRA0 o INVA'.
		correct_val (any): Valor para registros existentes. Por defecto ValidationStates.CORRECTO.value.
		incorrect_val (any): Valor inicial y de fallo. Por defecto ValidationStates.INCORRECTO.value.

	Returns:
		pd.DataFrame: El DataFrame modificado con la actualización de auditoría
			histórica consolidada para esa anualidad.
	"""
	if df_evaluated_AI is None:
		df_evaluated_AI = inventories_source.evaluatedPeriods[year].get_data(format)

	# Inicialización defensiva: Todo activo se presume ausente hasta que se demuestre lo contrario
	df_evaluated_AI[val_column_name] = incorrect_val

	# --- BUCLE RETROSPECTIVO INTERNO ---
	# Recorre los índices históricos de manera inversa (i disminuye gradualmente hasta 1)
	for i in tqdm(range(year + 1, 0, -1), desc=f"      ↳ Año {year + 1}", leave=False):
		tqdm.write(f"{inventories_source.historicalRegistry[i - 1].__class__.__name__} [{i - 1}] <- {inventories_source.evaluatedPeriods[year].__class__.__name__} [{year + 1}]")
		# Optimización Crítica: Si ya se resolvieron todos los estados, rompemos el bucle
		if not (df_evaluated_AI[val_column_name] == incorrect_val).any():
			break
			
		# Recuperación del inventario histórico de contraste (Pestaña del mismo formato técnico)
		df_current_historical_AI = inventories_source.historicalRegistry[i - 1].get_data(format)

		# --- FILTRADO CRÍTICO POR COLUMNA 'OPERACIÓN' ---
		if op_column_name in df_current_historical_AI.columns:
			# Identificamos si el registro histórico actual es el inventario inicial BRA0 (Índice 0)
			is_bra0 = (i - 1 == 0)
			
			# Normalizamos la columna eliminando espacios y convirtiendo a mayúsculas
			operacion_clean = df_current_historical_AI[op_column_name].astype(str).str.strip().str.upper()
			
			if is_bra0:
				# Regla Excepcional para BRA0: Se descarta estrictamente lo marcado como 'N'.
				# Los valores vacíos (convertidos a 'NAN' por astype) y 'S' se mantienen válidos.
				valid_operation_mask = operacion_clean != "N"
			else:
				# Regla Estándar para INVA: Únicamente se admiten los registros marcados explícitamente como 'S'.
				valid_operation_mask = operacion_clean == "S"
				
			df_current_historical_AI = df_current_historical_AI[valid_operation_mask]

		# Máscara de optimización: Se seleccionan estrictamente las filas pendientes por resolver
		df_evaluated_AI_mask = df_evaluated_AI[df_evaluated_AI[val_column_name] == incorrect_val]

		# Si tras el filtrado el histórico se quedó vacío, saltamos la iteración de este año
		if df_current_historical_AI.empty:
			continue

		# Invocación de la búsqueda cruzada utilizando la sub-máscara indexada
		validation_results = validate_iua_existence(
			df_to_validate=df_evaluated_AI_mask,
			df_reference=df_current_historical_AI,
			iua_column_name=iua_column_name,
			target_correct_value=ValidationStates.CORRECTO.value,
			target_incorrect_value=ValidationStates.INCORRECTO.value
		)
		
		# Inyección segura de resultados usando alineación estricta de índices (.loc)
		df_evaluated_AI.loc[df_evaluated_AI_mask.index, val_column_name] = validation_results

	return df_evaluated_AI


def validate_asset_inventory_historical_existence_all_years(
	df_consolidated: pd.DataFrame,
	inventories_source: AssetInventoriesCollection,
	format: Formats,
	years: int = 6,
	exit_year_column_name: str = 'Año salida operación',
	iua_column_name: str = 'IUA ajustado',
	op_column_name: str = 'Operación',
	correct_val: any = ValidationStates.CORRECTO.value,
	incorrect_val: any = ValidationStates.INCORRECTO.value
) -> pd.DataFrame:
	"""Orquesta de manera integral la validación histórica sobre la matriz consolidada.

	Segmenta el DataFrame maestro combinando criterios de temporalidad basados en la columna
	de salida de operación, ejecuta las auditorías retrospectivas por fragmentos anuales
	aislados y consolida las respuestas unificando la memoria de forma segura mediante un `.copy()`.

	Args:
		df_consolidated (pd.DataFrame): Gran matriz acumulada de todas las declaraciones BRAFO.
		inventories_source (AssetInventoriesCollection): Contenedor estructurado de accesos polimórficos.
		format (Formats): Formato bajo auditoría.
		years (int): Horizonte total de control temporal. Por defecto 6.
		exit_year_column_name (str): Columna que define la anualidad del registro.
			Por defecto 'Año salida operación'.
		iua_column_name (str): Nombre de la columna del identificador. Por defecto 'IUA ajustado'.
		correct_val (any): Valor exitoso. Por defecto ValidationStates.CORRECTO.value.
		incorrect_val (any): Valor fallido. Por defecto ValidationStates.INCORRECTO.value.

	Returns:
		pd.DataFrame: Un único DataFrame integrado con la columna histórica de existencia
			poblada de forma segura para todos los periodos cronológicos.
	"""
	validated_years_list = []

	# Iteración controlada sobre el rango de ventanas anuales declaradas en el pipeline
	for year_idx in tqdm(range(years - 1), desc=f"   ↳ Procesando años para {format.name}", leave=False):   

		# Segmentación temporal: Se aísla la anualidad actual. El uso de .copy() rompe la referencia
		# de vista de Pandas y destruye por completo el riesgo de alertas 'SettingWithCopyWarning'.
		df_yearly = df_consolidated[df_consolidated[exit_year_column_name] == (2021 + year_idx)].copy()

		# Ejecución de la auditoría retrospectiva sobre el fragmento anual aislado
		df_yearly = validate_asset_inventory_historical_existence(
			df_evaluated_AI=df_yearly,
			inventories_source=inventories_source,
			format=format,
			year=year_idx,
			iua_column_name=iua_column_name,
			op_column_name=op_column_name,
			val_column_name=ValidationColumnNames.IUA_EXISTENCE.value,
			column_mapping={} 
		)
		
		if df_yearly.empty:
			continue
		
		# Acumulación de la porción anual validada con éxito
		validated_years_list.append(df_yearly)

	# --- INTEGRACIÓN CRONOLÓGICA ---
	if validated_years_list:
		tqdm.write(f"📊 Consolidando e integrando unicidad para {format.name}...")
		
		# Re-unificación consecutiva de la memoria histórica en una única matriz maestra funcional
		df_format_consolidated = pd.concat(validated_years_list, ignore_index=True)
		return df_format_consolidated
	else:
		# Fallback defensivo: Si la segmentación no arrojó registros válidos, retorna el objeto intacto
		return df_consolidated


#--------------------------------------------------------------------------
# Validación de Unicidad Trans-Anual e Interna de Declaraciones
#--------------------------------------------------------------------------
def validate_iua_uniqueness(
	df_consolidated: pd.DataFrame,
	iua_column_name: str = 'IUA ajustado',
	fu_column_name: str = 'FU',
	exit_year_column_name: str = 'Año salida operación',
	val_column_name: str = 'IUA único en BRAFO',
	target_correct_value: any = ValidationStates.CORRECTO.value,
	target_incorrect_value: any = ValidationStates.INCORRECTO.value
) -> pd.DataFrame:
	"""Valida que los códigos de infraestructura IUA no se dupliquen dentro del mismo año.

	Detecta si un identificador físico fue declarado más de una vez dentro de una misma
	anualidad contable. Si un IUA posee copias duplicadas en el mismo año y al menos una
	de sus filas presenta un valor de FU igual a 100, absolutamente todas las apariciones
	de ese código (independientemente de su valor de FU individual) se marcarán como INCORRECTO.

	Args:
		df_consolidated (pd.DataFrame): Matriz unificada e integrada de todos los periodos.
		iua_column_name (str): Columna del identificador a escanear. Por defecto 'IUA ajustado'.
		fu_column_name (str): Columna del campo FU para evaluar la excepción. Por defecto 'FU'.
		exit_year_column_name (str): Columna de la anualidad contable. Por defecto 'Año salida operación'.
		val_column_name (str): Columna destino de la métrica de duplicados.
			Por defecto 'IUA único en BRAFO'.
		target_correct_value (any): Asignación si el IUA es único en el año o exento. Por defecto
			ValidationStates.CORRECTO.value.
		target_incorrect_value (any): Asignación si el IUA posee copias inválidas en su grupo anual.
			Por defecto ValidationStates.INCORRECTO.value.

	Returns:
		pd.DataFrame: El DataFrame consolidado con la columna de validación poblada.
	"""
	if df_consolidated.empty:
		df_consolidated[val_column_name] = None
		return df_consolidated

	# Normalización forzada de strings para mitigar falsos negativos por espacios rebeldes
	series_to_check = df_consolidated[iua_column_name].astype(str).str.strip()
	years_to_check = df_consolidated[exit_year_column_name].astype(str).str.strip()

	# Construcción de la matriz transitoria indexada para evaluar el par Clave-Año
	df_temp = pd.DataFrame({
		'iua': series_to_check,
		'year': years_to_check,
		'fu_is_100': pd.to_numeric(df_consolidated[fu_column_name], errors='coerce') == 100
	})

	# 1. Identificamos duplicados básicos dentro del mismo año (todas las ocurrencias quedan como True)
	is_duplicated_same_year = df_temp.duplicated(subset=['iua', 'year'], keep=False)

	# 2. PROPAGACIÓN DE LA INFRACCIÓN: Evaluamos por grupo (IUA + Año) si "al menos uno" tiene FU == 100
	# .transform('any') propaga el True a todas las filas que compartan el mismo IUA y Año
	group_has_fu_100 = df_temp.groupby(['iua', 'year'])['fu_is_100'].transform('any')

	# El registro es una violación real si está duplicado en su año Y el lote activa la alerta del FU
	actual_violation = (is_duplicated_same_year & group_has_fu_100).to_numpy()

	# Asignación de enums basándose en la máscara lógica condicional combinada
	df_consolidated[val_column_name] = np.where(
		actual_violation,
		target_incorrect_value,
		target_correct_value
	)

	return df_consolidated


def validate_iua_uniqueness_distinct_years(
	df_consolidated: pd.DataFrame,
	iua_column_name: str = 'IUA ajustado',
	fu_column_name: str = 'FU',
	val_column_name: str = 'IUA único mismo año',
	exit_year_column_name: str = 'Año salida operación',
	target_correct_value: any = ValidationStates.CORRECTO.value,
	target_incorrect_value: any = ValidationStates.INCORRECTO.value
) -> pd.DataFrame:
	"""Efectúa la auditoría de consistencia y duplicación trans-anual de códigos IUA.

	Un registro se marcará como INCORRECTO si su código IUA aparece registrado en más de 
	una anualidad fiscal diferente (trans-anual) Y al menos una de las apariciones históricas 
	de ese grupo posee un valor de FU igual a 100 (la infracción arrastra a todo el grupo).

	Args:
		df_consolidated (pd.DataFrame): Matriz consolidada de inventarios multi-anuales.
		iua_column_name (str): Columna del identificador único. Por defecto 'IUA ajustado'.
		fu_column_name (str): Columna del campo FU para evaluar la excepción. Por defecto 'FU'.
		val_column_name (str): Campo destino de la auditoría cronológica.
			Por defecto 'IUA único mismo año'.
		exit_year_column_name (str): Columna de control que determina la anualidad contable.
			Por defecto 'Año salida operación'.
		target_correct_value (any): Estado si las copias están confinadas a un solo año o exentas.
			Por defecto ValidationStates.CORRECTO.value.
		target_incorrect_value (any): Estado si el activo viaja entre años distintos y algún FU es 100.
			Por defecto ValidationStates.INCORRECTO.value.

	Returns:
		pd.DataFrame: El DataFrame enriquecido con la columna de diagnóstico trans-anual.
	"""
	if df_consolidated.empty:
		df_consolidated[val_column_name] = None
		return df_consolidated

	# --- EXTRACCIÓN Y AISLAMIENTO DE TIPOS MEDIANTE ARRAYS PLANOS ---
	raw_iua = df_consolidated[iua_column_name].to_numpy().flatten()
	
	# Sanitización estricta de años para evitar que flotantes (2023.0) rompan el conteo de grupos
	parsed_years = pd.to_numeric(df_consolidated[exit_year_column_name], errors='coerce')
	clean_year_series = np.where(parsed_years.notna(), parsed_years.astype(str).str.replace(r'\.0$', '', regex=True), 'SIN_ANUALIDAD')
	raw_year = pd.Series(clean_year_series).to_numpy().flatten()
	
	# Sanitización de espacios en blanco en las cadenas de texto
	clean_iua = [str(item).strip() for item in raw_iua]
	clean_year = [str(item).strip() for item in raw_year]
	
	# Convertimos a numérico de forma vectorizada el campo FU
	fu_values = pd.to_numeric(df_consolidated[fu_column_name], errors='coerce').to_numpy().flatten()
	fu_is_100_mask = fu_values == 100

	# Construcción de la matriz transitoria con índice limpio por defecto (0, 1, 2...)
	df_temp = pd.DataFrame({
		'iua': clean_iua,
		'year': clean_year,
		'fu_is_100': fu_is_100_mask
	})
	
	# 1. EVALUACIÓN CRONOLÓGICA GLOBAL:
	unique_years_per_iua = df_temp.groupby('iua')['year'].transform('nunique').to_numpy().flatten()
	is_trans_annual = unique_years_per_iua > 1

	# 2. PROPAGACIÓN DE LA CONDICIÓN FU:
	group_has_fu_100 = df_temp.groupby('iua')['fu_is_100'].transform('any').to_numpy().flatten()

	# La infracción trans-anual ocurre si el IUA viaja en el tiempo Y el grupo tiene algún registro con FU == 100
	actual_violation = is_trans_annual & group_has_fu_100

	# ASIGNACIÓN FINAL PURAMENTE POSICIONAL
	df_consolidated[val_column_name] = np.where(
		actual_violation,
		target_incorrect_value,
		target_correct_value
	)

	return df_consolidated


def patch_brafo_historical_exceptions(
	df_consolidated: pd.DataFrame,
	inventories_source: AssetInventoriesCollection,
	current_format: Formats,
	val_column_name: str = 'IUA ajustado en BRA0 o INVA',
	iua_column_name: str = 'IUA ajustado',
	incorrect_val: any = ValidationStates.INCORRECTO.value,
	correct_val: any = ValidationStates.CORRECTO.value
) -> pd.DataFrame:
	"""Aplica parches excepcionales de validación histórica sobre datos consolidados.

	Esta función actúa como un mecanismo de rescate post-validación estándar.
	Si un formato posee reglas excepcionales (ej. buscar F9 en F8, o F10 tanto 
	en F6 como en F9), extrae los registros que fallaron la validación estándar
	y busca su existencia en el acumulado histórico de los formatos alternativos.

	Args:
		df_consolidated (pd.DataFrame): DataFrame unificado del formato actual.
		inventories_source (AssetInventoriesCollection): Fuentes de inventarios históricos.
		current_format (Formats): Enum del formato que se está evaluando.
		val_column_name (str): Nombre de la columna de estado de existencia.
		iua_column_name (str): Nombre de la columna del identificador único IUA.
		incorrect_val (any): Valor que representa un registro no encontrado.
		correct_val (any): Valor que representa un registro correcto.

	Returns:
		pd.DataFrame: El DataFrame consolidado con las excepciones aplicadas.
	"""
	# Mapeo flexible: Cada formato puede apuntar a una lista de formatos de rescate
	exception_mapping = {
		Formats.formato9_UC_equipos_SE.name: [Formats.formato8_UC_eq_linea],
		Formats.formato10_CC.name: [Formats.formato6_UC_SE, Formats.formato9_UC_equipos_SE]  # F10 busca en F6 y F9
	}

	format_name = current_format.name

	# Si el formato actual no requiere tratamiento excepcional, se retorna intacto
	if format_name not in exception_mapping:
		return df_consolidated

	# Obtener la lista de formatos alternativos asignados para el rescate
	fallback_formats = exception_mapping[format_name]

	# Filtrar la máscara de los registros que la validación estándar declaró como INCORRECTOS
	pending_mask = df_consolidated[val_column_name] == incorrect_val
	df_pending = df_consolidated.loc[pending_mask]

	# Si no hay registros incorrectos, no hay nada que subsanar
	if df_pending.empty:
		return df_consolidated

	# Universo histórico consolidado de todos los formatos de rescate autorizados
	historical_pool_set = set()
	
	# Recorremos cada uno de los formatos alternativos configurados
	for fallback_format in fallback_formats:
		# Barremos hacia atrás todos los años históricos disponibles para ese formato específico
		for historical_inventory in inventories_source.historicalRegistry:
			try:
				df_hist_fallback = historical_inventory.get_data(fallback_format)
				if not df_hist_fallback.empty and iua_column_name in df_hist_fallback.columns:
					# Extraer, limpiar e incorporar los IUAs al set global de match
					clean_hist_iuas = df_hist_fallback[iua_column_name].astype(str).str.strip()
					historical_pool_set.update(clean_hist_iuas.to_numpy().flatten())
			except Exception:
				# Si un formato o pestaña no existe en un año viejo, continúa defensivamente
				continue

	# Si logramos consolidar un universo de rescate, cruzamos los datos vectorialmente
	if historical_pool_set:
		s_validate = df_pending[iua_column_name].astype(str).str.strip()
		is_rescued = s_validate.isin(historical_pool_set)
		
		# Inyección directa sobre las posiciones originales que estaban en INCORRECTO
		df_consolidated.loc[pending_mask, val_column_name] = np.where(
			is_rescued, 
			correct_val, 
			df_consolidated.loc[pending_mask, val_column_name]
		)

	return df_consolidated


def validate_non_empty_columns(
	df_consolidated: pd.DataFrame,
	format: Formats,
	fu_column_name: str = 'FU',
	required_columns: list[str] = None,
	val_column_name: str = 'Sin Vacíos Importantes',
	detail_column_name: str = 'Campos Vacíos Detectados',
	target_correct_value: any = ValidationStates.CORRECTO.value,
	target_incorrect_value: any = ValidationStates.INCORRECTO.value
) -> pd.DataFrame:
	"""Valida que las columnas obligatorias del inventario no contengan valores nulos o vacíos.

	Genera dos columnas de salida:
	1. Estado general (CORRECTO / INCORRECTO).
	2. Detalle textual de los campos específicos que resultaron vacíos en la fila.

	Args:
		df_consolidated (pd.DataFrame): DataFrame del formato bajo evaluación.
		format (Formats): Enum del formato actual.
		fu_column_name (str): Nombre de la columna FU.
		required_columns (list[str], opcional): Lista de columnas a auditar.
		val_column_name (str): Nombre de la columna de estado general.
		detail_column_name (str): Nombre de la columna con el detalle de campos vacíos.
		target_correct_value (any): Estado para filas válidas.
		target_incorrect_value (any): Estado para filas con vacíos no permitidos.

	Returns:
		pd.DataFrame: DataFrame enriquecido con estado y detalle de vacíos.
	"""
	if df_consolidated.empty:
		df_consolidated[val_column_name] = None
		df_consolidated[detail_column_name] = None
		return df_consolidated

	# Lista base estandarizada
	if required_columns is None:
		required_columns = [
			'Tipo Inventario', 'Cantidad', 'IUA ajustado', 'IUL', 'Código Transformador',
			'Código SUI', 'Capacidad', 'Número de fases', 'UC asimilada', 'IUA elemento',
			'Código elemento', 'CR', 'PU', 'FU', 'RPP', 'Compartido con Alumbrado público',
			'Ubicación', 'Grupo calidad', 'Código Dane', 'Año entrada operación',
			'Año salida operación', 'Salinidad', 'Unidad Constructiva', 'Año salida operación.1', 'Año'
		]

	# 1. Filtrar columnas existentes
	existing_cols = [col for col in required_columns if col in df_consolidated.columns]

	if not existing_cols:
		df_consolidated[val_column_name] = target_correct_value
		df_consolidated[detail_column_name] = "NINGUNO"
		return df_consolidated

	# 2. Sub-matriz de inspección
	sub_df = df_consolidated[existing_cols]

	# Detectar celdas nulas, None, NaN o strings vacíos/espacios
	is_null_mask = sub_df.isna()
	is_empty_str_mask = sub_df.astype(str).apply(lambda x: x.str.strip()).isin(['', 'nan', 'None'])
	invalid_cells_matrix = is_null_mask | is_empty_str_mask

	# -------------------------------------------------------------------------
	# EXCEPCIÓN: FORMATOS 6 Y 10 (FU >= 100)
	# -------------------------------------------------------------------------
	format_name = format.name
	is_target_format = format_name in [Formats.formato6_UC_SE.name, Formats.formato10_CC.name]

	if is_target_format and fu_column_name in df_consolidated.columns:
		fu_numeric = pd.to_numeric(df_consolidated[fu_column_name], errors='coerce').fillna(0)
		fu_ge_100_mask = fu_numeric >= 100

		element_cols = ['IUA elemento', 'Código elemento']
		for col in element_cols:
			if col in invalid_cells_matrix.columns:
				invalid_cells_matrix.loc[fu_ge_100_mask, col] = False

	# 3. CONSTRUCCIÓN DEL DETALLE TEXTUAL (Vectorización rápida con dot)
	# Multiplica la matriz booleana por los nombres de las columnas separados por coma
	cols_with_comma = invalid_cells_matrix.columns + ", "
	raw_details = invalid_cells_matrix.dot(cols_with_comma).str.rstrip(", ")

	# Si la fila no tiene vacíos, coloca "Ninguno"
	df_consolidated[detail_column_name] = np.where(
		raw_details == "",
		"NINGUNO",
		raw_details
	)

	# 4. ASIGNACIÓN DEL ESTADO GENERAL
	has_any_empty_in_row = invalid_cells_matrix.any(axis=1).to_numpy()
	df_consolidated[val_column_name] = np.where(
		has_any_empty_in_row,
		target_incorrect_value,
		target_correct_value
	)

	return df_consolidated
