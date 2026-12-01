# Documentación técnica completa

## 1. Propósito y alcance

Este proyecto implementa una aplicación de escritorio para auditar inventarios técnicos de activos asociados a los reportes **INVA, INVTR y BRAFO**, con BRA0 como referencia histórica. La aplicación lee libros de Excel por formato y período, normaliza sus columnas, ejecuta reglas configurables y genera un libro Excel con los resultados y el detalle de los hallazgos. El modo consolidado es el predeterminado: una sola ejecución procesa los tres informes y produce un reporte común con hojas por informe/formato.

Esta guía se basa en los archivos fuente y de configuración que están presentes en el proyecto. Distingue:

- **Aplicación vigente:** `main.py` y el flujo de `src/ui`, `src/workers`, `src/validations` y `lib`.
- **Código heredado:** funciones de `src/validation.py` y el lanzador `main (deprecated).py`.
- **Archivos generados o auxiliares:** ejemplos de reportes, cachés de Python, accesos directos y una página HTML que no participa en la aplicación CREG.

La raíz contiene `requirements.txt` como manifiesto de dependencias. El `README.md` documenta la preparación del entorno y recomienda Python 3.10 o posterior; las versiones de paquetes no están fijadas en el manifiesto.

## 2. Lenguajes y tecnologías

| Lenguaje / tecnología | Uso |
|---|---|
| **Python** | Aplicación principal, interfaz, lectura y transformación de datos, reglas de validación y exportación. |
| **JSON** | Alias de columnas, mapeos y esquemas de tipos de datos configurables. |
| **QSS / CSS-like** | Hoja de estilo de Qt: temas claro/oscuro de la interfaz PyQt5. `src/theme.py` compila variables CSS a QSS. |
| **PyQt5 (launcher visual)** | `launcher.py` ofrece tarjetas de modo, detección de fuentes y apertura del asistente principal. |
| **Batch de Windows (`.bat`)** | Lanza `launcher.py` con `py -3` o el `python` disponible en PATH. |
| **VBScript (`.vbs`)** | Lanza el launcher ocultando la ventana de consola. |
| **JavaScript, HTML y CSS** | Implementan una página estática de Tres en Raya dentro de `exports/index.html`; no forman parte del validador CREG. |
| **Excel (`.xlsx` / `.xls`)** | Formato de entrada de inventarios y catálogo UUCC, y formato de salida de los reportes. |

### Bibliotecas Python identificadas

- **PyQt5:** ventana, controles gráficos, señales, temporizador e hilo de trabajo.
- **pandas:** lectura de Excel, tablas, normalización, filtros y consolidación.
- **openpyxl:** escritura/estilización de libros y hojas Excel.
- **tqdm:** progreso textual usado por utilidades y código heredado.
- **Biblioteca estándar:** `os`, `sys`, `json`, `pathlib`, `shutil`, `datetime`, `time`, `re`, `unicodedata`, `typing`, `dataclasses`, `enum`, `abc` y `concurrent.futures`.

Los imports presentes no incluyen una definición versionada de estas dependencias; deben instalarse/configurarse en el entorno de ejecución.

## 3. Cómo iniciar la aplicación

1. Abrir la carpeta en Windows.
2. Ejecutar `py -3 launcher.py`, `CREG_Validator.bat` o `CREG Validator Launcher.vbs`.
3. En la pantalla inicial elegir **Consolidado (recomendado)** o **Individual**, seleccionar la carpeta raíz y, si se desea, cambiar el Excel de salida.
4. El launcher muestra un semáforo con los libros detectados (INVA, INVTR, BRAFO y UUCC) y abre el asistente con `main.py`.
5. En el asistente revisar fuentes y años, marcar formatos y reglas, y pulsar **Iniciar Pipeline de Auditoría**.

También se puede abrir directamente el asistente con `py -3 main.py --mode consolidated`. Para un informe puntual, usar `py -3 main.py --mode individual --report-type INVTR`; también se admiten `--source-root` y `--output`. Se recomienda `py -3` porque `python` puede corresponder al alias de Microsoft Store en algunos equipos.

## 4. Flujo de datos de extremo a extremo

1. **Arranque:** `launcher.py` muestra la pantalla de bienvenida y abre `main.py`; este construye `QApplication`, usa el estilo Fusion, instancia `AuditApp` y entra al bucle de eventos de Qt.
2. **Configuración:** la UI entrega la lista `report_types`, años, formatos, reglas seleccionadas, columnas de detalle, rutas de entrada y salida. El modo consolidado envía `["INVA", "INVTR", "BRAFO"]`.
3. **Trabajo en segundo plano:** `AuditApp` inicia `PipelineWorker`, un `QThread`; las señales de progreso actualizan la barra inferior sin bloquear la interfaz.
4. **Rutas e índices de año:** el trabajador actualiza `DataPaths.ROOT` con la ruta elegida, interpreta alias consolidados con `_resolve_report_types` y convierte años a índices relativos usando 2020 como año base (índice 0).
5. **Fuentes:** `get_sources_registry` prepara los inventarios INVA, INVTR, BRAFO y BRA0 necesarios para la evaluación y el contexto histórico, y un `UUCCCatalog` para el maestro de unidades constructivas. En modo consolidado se exigen los tres libros evaluados para cada año del rango.
6. **Lectura:** `AssetInventory.get_data` lee la hoja que corresponde al formato conservando los tipos originales el tiempo necesario para marcar las celdas numéricas, convierte valores a texto, aplica mapeo/esquema y agrega año y trazabilidad del archivo/fila. INVA e INVTR se leen en modo estricto: si falta la hoja seleccionada se informa el problema en vez de continuar con una tabla vacía.
7. **Referencias entre informes:** para INVA se reúnen códigos IUS/IUL de hojas básicas y los IUA de transformadores de referencia. Para INVTR se cargan `Causas desviación ejecución`, el plan de inversión de INVA y los IUA de BRAFO para contrastar `IUA ajustado` e `IUA remplazado`. Si falta una referencia necesaria, la regla correspondiente informa que no puede verificar el cruce.
8. **Consolidación por informe y formato:** el trabajador concatena los períodos evaluados por cada reporte y mantiene el origen en `__SOURCE_FILE__`; el nombre de hoja final incluye el prefijo del informe cuando hay más de uno.
9. **Reglas:** el registro `VALIDATIONS_REGISTRY` determina las reglas disponibles por tipo de reporte. La UI muestra la unión de reglas de los informes seleccionados y el pipeline usa solo las del informe que se está procesando. Para cada regla activa se construyen sus parámetros con el contexto del formato, años, columnas y fuentes; si la metadata declara formatos aplicables, se respeta esa restricción.
10. **Ejecución:** `ValidationEngine` recoge hallazgos de cada regla y agrega `ESTADO_VALIDACION` y `DETALLE_ERRORES`. La unicidad del mismo año compara también los IUAs de los otros informes de la corrida consolidada. Con varias reglas, el motor las ejecuta en un conjunto de hilos.
11. **Detalle opcional:** si el usuario activa una columna de detalle para una regla, se añade al DataFrame el estado específico de esa regla.
12. **Salida:** se genera un solo libro Excel con `Resumen`, `Errores`, `Advertencias`, `Detalle por formato`, `Detalle por campo` y una hoja por informe/formato; cada hallazgo incluye la columna `Informe`, trazabilidad de origen y se aplican estilos/filtros.
13. **Fin:** las señales notifican éxito o error. La UI reactiva los controles y abre la vista interactiva con filtros por informe, formato y texto.

### Convenciones temporales

- `BASE_YEAR` es 2020.
- `get_file_year_index(2020)` devuelve `0`, 2021 devuelve `1`, etc.; los años previos se limitan a 0.
- El nombre interno de la columna de trazabilidad de los objetos de inventario es `Año_Evaluado`.
- La lectura registra el nombre del archivo y la fila original de Excel (`__SOURCE_FILE__`, `__SOURCE_EXCEL_ROW__`); el reporte usa esos datos para señalar el origen del hallazgo.

## 5. Estructura de carpetas y archivos

### Raíz

| Ruta | Función |
|---|---|
| `launcher.py` | Pantalla inicial visual: modos consolidado/individual, rutas con drag & drop, detección de fuentes y apertura del asistente. |
| `main.py` | Punto de entrada vigente del asistente; acepta `--mode`, `--report-type`, `--source-root` y `--output`. |
| `main (deprecated).py` | Orquestador antiguo de auditoría por lotes. Está marcado como obsoleto y no debe confundirse con el flujo de la UI. |
| `CREG_Validator.bat` | Cambia el directorio de trabajo a la ubicación del propio batch y ejecuta el launcher con `py -3` o `python`. |
| `CREG Validator Launcher.vbs` | Inicia el launcher sin mostrar la ventana de consola y espera a que termine. |
| `CREG Validator.lnk` | Acceso directo de Windows que apunta al `.vbs`; no necesita regenerarse. |
| `test.py` | Pruebas manuales basadas en `assert` y una prueba opcional de lectura de un Excel local. No es una suite integrada con un runner de pruebas. |
| `tests/` | Suite `unittest`: reglas INVA/INVTR, rutas, unicidad entre informes, carga de fuentes y ejecución consolidada. |
| `requirements.txt` | Dependencias Python necesarias para ejecutar la aplicación. |
| `.editorconfig` | Convenciones de edición del proyecto. |
| `config/` | Configuración JSON para aliases y tipos. |
| `lib/` | Enums, rutas, normalización, configuración de columnas y utilidades Excel compartidas. |
| `src/` | Modelo de inventarios, motor, UI, hilo de trabajo, temas y reglas. |
| `exports/` | Reportes Excel de ejecuciones anteriores y `index.html`; no es código de la aplicación. |
| `.vscode/` | Preferencias/extensiones recomendadas para Visual Studio Code. |
| `__pycache__/` y `src/**/__pycache__/` | Bytecode generado por Python; no son fuentes editables ni forman parte del inventario de métodos documentados. |

### `src/`

| Ruta | Responsabilidad |
|---|---|
| `asset_inventories.py` | Clases para leer inventarios BRA0/INVA/INVTR/BRAFO, catálogo UUCC y colección de fuentes. |
| `config_validations.py` | Registro de reglas disponibles según el tipo de reporte. |
| `field_concept.py` | Catálogo de conceptos regulatorios y construcción de restricciones atómicas por alias presente. |
| `schema_validation.py` | Evaluación genérica de restricciones para columnas. |
| `validation_system.py` | Contratos de validación, hallazgos, severidad y motor de ejecución. |
| `validation.py` | Funciones heredadas de validación procedural; no son el motor que usa la UI actual. |
| `widgets.py` | Controles reutilizables para la interfaz (arrastrar rutas y tarjetas). |
| `theme.py` | Variables y estilos QSS, tema claro/oscuro y compilador de variables. |
| `workers/pipeline_worker.py` | Ejecución del pipeline fuera del hilo gráfico y exportación Excel. |
| `ui/main_window.py` | Ventana principal, conexiones de eventos, coordinación del trabajador y resultados. |
| `ui/components/results_dialog.py` | Resumen de ejecución y vista de errores/advertencias con búsqueda y filtros por informe y formato. |
| `ui/components/header.py` | Cabecera, selector de modo consolidado/individual, selector de informe, configuración y tema. |
| `ui/components/step_navigator.py` | Navegación lateral del asistente por tres pasos. |
| `ui/components/bottom_bar.py` | Estado, progreso, cronómetro y botones de acción. |
| `ui/tabs/tab_general.py` | Rutas, semáforo de fuentes y parámetros temporales. |
| `ui/tabs/tab_formats.py` | Selección y filtrado de formatos. |
| `ui/tabs/tab_rules.py` | Selección de reglas y columnas de detalle; muestra la unión de informes seleccionados. |
| `ui/components/__init__.py`, `ui/tabs/__init__.py`, `ui/__init__.py`, `workers/__init__.py` | Paquetes Python y exportaciones/imports convenientes. |
| `assets/ICONO AIR-E.png` | Recurso visual usado como icono/logotipo. |
| `validations/` | Implementaciones atómicas, de negocio e intertablas registradas por la aplicación. |

### `config/`

| Archivo | Función |
|---|---|
| `columnas.json` | Alias configurables por concepto y mapeo opcional de renombrado directo. |
| `Campos_BRAFO_N1.json` | Tipos para las columnas presentes en inventarios BRAFO del grupo N1. |
| `Campos_BRAFO_N234.json` | Tipos para BRAFO de formatos N234. |
| `Campos_INVA_N1.json` | Tipos para INVA/BRA0 del grupo N1 según el esquema cargado por las clases de inventario. |
| `Campos_INVA_N234.json` | Tipos para INVA/BRA0 de formatos N234. |
| `Campos_INVTR_N1.json` | Tipos para INVTR N1 (formatos 11 y 12), extraídos de la hoja oficial `Campos INVTR N1`. |
| `Campos_INVTR_N234.json` | Tipos para INVTR formatos 4–10, extraídos de la hoja oficial `Campos INVTR N234`. |

Los esquemas son diccionarios de nombre de columna a tipo (`str`, `float`, `int`, etc.). Se filtran a las columnas presentes antes de aplicar el casteo. Un error de casteo se imprime como advertencia y se conserva el tipo que pandas haya leído.

### `exports/`

Contiene libros con nombres como `Reporte_Consolidado_Validaciones_*.xlsx`, que son resultados de ejecuciones anteriores o pruebas; no son plantillas fuente de reglas. `exports/index.html` es una página independiente de Tres en Raya y no es una pantalla ni un reporte del validador.

## 6. Referencia de módulos, clases y métodos

### 6.1 Entrada, configuración y utilidades

#### `main.py`

- `parse_args(argv)`: lee `--mode` (`consolidated`, `individual`, `INVA`, `INVTR`, `BRAFO`, `BRA0`), `--report-type`, `--source-root` y `--output`.
- `main(argv)`: crea la aplicación PyQt5, fija estilo Fusion, construye y maximiza `AuditApp` con esos valores iniciales, y ejecuta el bucle de eventos.

#### `launcher.py`

- `LauncherWindow.__init__()`, `_init_ui()`, `_extra_styles()`: construyen la pantalla de bienvenida con tarjetas de modo, filas de rutas y botones.
- `_path_row(label, entry, browse_callback)`: fila reutilizable con `PathDropLineEdit` y botón de exploración.
- `_load_defaults()`, `_on_mode_changed(button_id)`, `_on_source_changed(path)`, `_update_status()`: cargan valores iniciales y refrescan el semáforo de libros detectados.
- `_browse_source()`, `_browse_output()`, `_open_column_config()`: selección de rutas y acceso a `columnas.json`.
- `_launch_app()`: valida la ruta de fuentes e inicia `main.py` con el modo, informe, raíz y salida elegidos.
- `main()`: punto de entrada del launcher.

#### `lib/enums.py`

- `AssetInventoryType`: enum de los reportes `BRA0`, `INVA`, `INVTR`, `BRAFO`.
- `CONSOLIDATED_MODE`: alias `INVA+INVTR+BRAFO` aceptado por el pipeline y la UI.
- `CONSOLIDATED_REPORT_TYPES`: orden canónico `["INVA", "INVTR", "BRAFO"]`.
- `SUPPORTED_REPORT_TYPES`: tipos admitidos por `_resolve_report_types`.
- `Formats`: enum de nueve hojas/formularios, desde `formato4_UC_transformadores` hasta `formato12_redes_N1`.
- `ValidationStates`: etiquetas `CUMPLE` y `NO CUMPLE` usadas por utilidades heredadas.
- `ValidationColumnNames`: nombres estandarizados para resultados históricos, unicidad y validaciones.
- `InventoriesColumn`: catálogo de conceptos y listas de nombres/alias posibles de sus columnas.
- `InventoriesColumn.reload_from_config()`: delega en el cargador JSON de aliases.
- `FORMATS_N1` y `FORMATS_N234`: clasificación de formatos por nivel técnico; usada, entre otros, para elegir esquema y longitud IUA.
- `BASE_YEAR`: año 2020, origen de los índices relativos.

Al final del módulo se intenta cargar `columnas.json` para que aliases configurados reemplacen los valores en memoria. Ese bloque captura errores de carga.

#### `lib/paths.py`

- `DataPaths.set_root_path(new_root)`: actualiza la carpeta raíz de los datos.
- `DataPaths.get_config_dir()`: devuelve/crea `config`; en ejecución empaquetada lo busca junto al ejecutable y asegura que existan los JSON.
- `DataPaths.get_columns_config_path()`: devuelve la ruta de `columnas.json`.
- `DataPaths.ensure_config_files_exist(target_dir)`: copia JSON base a la carpeta destino si no están allí.
- `DataPaths.get_bra0_dir()`, `get_inva_dir()`, `get_invtr_dir()`, `get_brafo_dir()`: calculan subcarpetas de cada inventario bajo `ROOT`.
- `DataPaths.get_bra0_file_path(index)`: construye `OR_BRA0_Año{index}.xlsx`.
- `DataPaths.get_inva_file_path(index)`: construye `OR_INVA_Año{index}_Rev2.xlsx`.
- `DataPaths.get_invtr_file_path(index)`: construye `OR_INVTR_Año{index}_Rev2.xlsx`.
- `DataPaths.get_brafo_file_path(index)`: construye `OR_BRAFO_Año{index}_Rev2.xlsx`.
- `DataPaths._resolve_inventory_file(preferred_dir, filename)`: busca primero en la subcarpeta institucional y luego directamente en la raíz seleccionada; acepta prefijos numéricos como `1. `, `2. ` y `3. `, y reporta ambigüedad si hay más de una coincidencia.
- `DataPaths.get_uucc_file_path()`: resuelve `UUCC.xlsx` bajo la raíz.
- `DataPaths.load_type_schema(filename)`: carga un JSON de esquema desde el directorio de configuración, con fallback a `config/` del proyecto.

`DataPaths.ROOT` tiene un valor inicial fijo del entorno de desarrollo; en la UI se cambia al directorio seleccionado. Para desplegar en otro equipo, se debe seleccionar una carpeta válida o revisar ese valor predeterminado.

#### `lib/column_config.py`

- `get_config_file_path()`: resuelve `columnas.json`.
- `ensure_columns_config_exists()`: crea la configuración con alias predeterminados y mapping vacío si falta.
- `load_columns_config()`: lee y normaliza aliases; admite el formato con claves `column_aliases` y `column_mapping`, y un formato plano; actualiza `InventoriesColumn`, el mapping global y el registro de conceptos si ya fue importado.
- `get_column_mapping()`: devuelve una copia del mapping de renombrado configurado.
- `open_columns_config_in_editor()`: abre el JSON en el editor predeterminado de Windows/macOS/Linux; devuelve éxito/fallo.
- `open_config_folder()`: abre la carpeta `config`; devuelve éxito/fallo.
- `DEFAULT_COLUMN_ALIASES`: respaldo y catálogo base de nombres aceptados.
- `_CURRENT_COLUMN_MAPPING`: mapping en memoria usado al estandarizar nombres.

#### `lib/functions.py`

- `get_file_year_index(year)`: convierte un año calendario al índice desde `BASE_YEAR` y limita índices inferiores a 0; ante `TypeError` escribe una advertencia y retorna `None`.
- `resource_path(relative_path)`: resuelve recursos tanto en ejecución normal como empaquetada con PyInstaller (`_MEIPASS`).
- `resolve_column(df, candidates)`: devuelve la primera columna existente en el orden de prioridad de candidatos.
- `resolve_all_columns(df, candidates)`: devuelve todas las columnas candidatas existentes sin duplicados y conservando el orden.
- `standardize_columns(df, column_mapping, type_schema)`: copia el DataFrame, renombra columnas y aplica los tipos definidos para columnas presentes; avisa si falla el casteo.
- `reorder_validation_columns(df)`: reubica al final las columnas reconocidas por `ValidationColumnNames`, respetando el orden del enum.
- `add_validation_detailed_column(df, failures, rule_name, val_column_name, correct_label)`: añade/modifica una columna en sitio, inicializada como `CUMPLE`, y marca con la severidad de los hallazgos de la regla indicada.
- `style_all_excel_sheets(file_or_wb, val_cols_names, accounting_cols)`: aplica estilos, encabezados, alineación, formatos contables, anchos de columna y alturas para saltos de línea a un libro/archivo Excel. Si recibe una ruta, guarda y cierra el libro; si recibe un Workbook, lo modifica en memoria.

#### `src/config_validations.py`

- `VALIDATIONS_REGISTRY`: mapa por tipo de reporte y clave interna de regla a `RuleMetadata`. Cada metadata incluye etiqueta, nombre de columna de detalle predeterminado, clase, constructor de parámetros y, opcionalmente, formatos aplicables. Es el catálogo que usa la interfaz y el trabajador.

### 6.2 Inventarios y validaciones genéricas

#### `src/asset_inventories.py`

- `AssetInventory.__init__(year)`: almacena el índice anual y crea caché de hojas.
- `AssetInventory.get_path()`: método base que devuelve `DataPaths.ROOT`; las subclases proporcionan la ruta del libro.
- `AssetInventory.get_type_schema(format)`: método base sin esquema específico.
- `AssetInventory.get_data(format, strict=False)`: lee la hoja de Excel, conserva indicadores sobre qué celdas numéricas estaban almacenadas como números, estandariza columnas y tipos, elimina nombres duplicados conservando la primera aparición, añade año, archivo y fila original, cachea y retorna copia. Con `strict=True` informa del problema y propaga la excepción cuando una hoja requerida no existe; en modo normal informa y devuelve un DataFrame vacío.
- `AssetInventory.get_auxiliary_data(sheet_name, header_row=None)`: carga y cachea una hoja auxiliar de referencia, como `formato2_basicaSE`, `formato3_basicaLineas` o `Causas desviación ejecución`; `header_row` permite indicar la fila de encabezado cuando no es la primera.
- `BRA0.__init__(year)`, `BRA0.get_path()`, `BRA0.get_type_schema(format)`: especializan la fuente de inventario inicial y seleccionan esquema N1/N234.
- `INVA.__init__(year)`, `INVA.get_path()`, `INVA.get_type_schema(format)`: especializan las fuentes anuales de inversión y seleccionan esquema N1/N234.
- `INVTR.__init__(year)`, `INVTR.get_path()`, `INVTR.get_type_schema(format)`: especializan las fuentes del informe de inversión transformada y seleccionan esquema INVTR N1/N234.
- `BRAFO.__init__(year)`, `BRAFO.get_path()`, `BRAFO.get_type_schema(format)`: especializan los reportes evaluados BRAFO y seleccionan esquema BRAFO N1/N234.
- `UUCCCatalog.__init__(path)`: recibe una ruta opcional y prepara caché.
- `UUCCCatalog.get_path()`: devuelve la ruta recibida o la ruta por defecto de `DataPaths`.
- `UUCCCatalog.get_data()`: abre el libro UUCC, busca una hoja cuya cabecera contenga “uucc” o usa la primera; limpia encabezados, cachea y devuelve copia. Reporta la falta/errores del archivo y devuelve DataFrame vacío.
- `AssetInventoriesCollection`: contenedor con diccionarios de BRAFO, INVA, INVTR, BRA0 y el catálogo UUCC.
- `get_sources_registry(start_year, end_year, uucc_path)`: crea las instancias de fuentes para el rango de índices; incluye BRA0 0 cuando el rango lo requiere.

#### `src/validation_system.py`

- `ValidationType`: clasifica regla como `ATOMIC`, `BUSINESSLOGIC` o `INTERTABLE`.
- `Severity`: valores de reporte `NO CUMPLE` y `REVISAR`.
- `ValidationFailure`: dataclass con índice de fila, nombre de regla, mensaje y severidad, y metadatos opcionales de campo, valor encontrado, valor esperado y tipo de validación.
- `ValidationParams`: contrato base abstracto para parámetros de regla.
- `EmptyValidationParams`: parámetros vacíos para reglas sin configuración.
- `BaseValidation.__init__(name, v_type, severity)`: almacena identificador visible, tipo y severidad por defecto.
- `BaseValidation.validate(df, params)`: interfaz abstracta; las reglas devuelven lista de `ValidationFailure` y no deberían cambiar el DataFrame.
- `RuleMetadata`: definición de una regla instanciable y parametrizable por la UI/pipeline; `applicable_formats` limita su ámbito si está definido.
- `ValidationEngine.__init__(df)`: reinicia el índice a `0..n-1`, copia la tabla y crea la lista de reglas.
- `ValidationEngine.add_rule(rule, params)`: agrega una regla y un diccionario de parámetros.
- `ValidationEngine._execute_rule(rule, df, params)`: invoca `validate`; es estático para poder despachar ejecución concurrente.
- `ValidationEngine.run(max_workers)`: ejecuta reglas secuencialmente cuando hay cero/una o en `ThreadPoolExecutor` cuando hay varias; propaga excepciones de reglas. Construye `ESTADO_VALIDACION`, `DETALLE_ERRORES` y un DataFrame detallado de hallazgos; retorna `(df, all_failures, df_reporte)`.

#### `src/schema_validation.py`

- `ConstraintVal`: tipo de una restricción; puede incluir valor y severidad en una tupla.
- `ColumnConstraint`: define restricciones para una columna: requerida/vacía, entero, longitudes, rangos, valores permitidos, expresión regular, predicado personalizado, mensaje y severidad.
- `ColumnConstraint.resolve(constraint_attr)`: separa valor y severidad explícita, o emplea la severidad por defecto.
- `SchemaValidationParams`: lista de restricciones que se aplicarán.
- `SchemaValidation.__init__(name, severity)`: crea una regla atómica genérica.
- `SchemaValidation.validate(df, params)`: verifica el tipo de parámetros y evalúa cada restricción para columnas existentes; produce hallazgos por fila. Evalúa nulos/vacíos, longitudes, rangos numéricos, entero, enumeraciones, regex y predicados vectorizados.

#### `src/field_concept.py`

- `FieldConcept`: describe un concepto regulatorio, sus alias, una fábrica de restricciones y descripción.
- `FieldConcept.get_aliases()`: resuelve los alias estáticos o invoca la función que los proporciona.
- `FieldConcept.build_constraints(df_columns, env)`: genera una restricción para cada alias presente en las columnas del DataFrame.
- `TIPO_INVENTARIO_ALLOWED_VALUES`: valores de tipo de inventario permitidos por BRA0/INVA/INVTR/BRAFO.
- `build_concept_registry()`: construye el catálogo de conceptos/restricciones atómicas. Conceptos presentes:
  - IUX: longitud máxima de 4.
  - IUA requerido: requerido y longitud 10 en N1 o 12 en N234.
  - Tipo de inventario: obligatorio y restringido según reporte.
  - Capacidad: mayor que cero; obligatoria en INVA/Formato 4.
  - Para la familia INVA/INVTR, RPP es opcional y debe ser numérico entre 0 y 1; los demás reportes conservan la restricción previa de valor binario requerido. “Incluido en el plan de inversión” sigue siendo requerido y binario 0/1.
  - Año de entrada: requerido fuera de BRAFO, entero entre 1900 y 2028.
  - Año de salida: vacío (advertencia) para BRA0/INVA/INVTR y requerido para BRAFO.
  - Área especial y niveles de baja: mínimo 0.
  - Plan aprobado, activo reconocido y UC especial: valores 0/1.
  - Código transformador, observaciones, grupo de calidad, fases y código DANE: requeridos.
  - Factores secundario/terciario: de 0 a 1.
  - FU/fracción de costo: requerido, mayor que 0 y hasta 100; en formatos 7, 8 y 10 solo 100.
  - IUA reemplazado: 10 caracteres N1 o 12 N234; IUA de transformador: 12 caracteres.
  - Latitud/longitud: rango geográfico, formato decimal y mínimo de dígitos exigido por el predicado.
  - Nivel alta: valores 3, 4 o 5; puede ser obligatorio para INVA/Formato 4.
  - Número de conductores: requerido y limitado a 0–5.
  - Operación, salinidad y sobrepuesto: S/N. Para la familia INVA/INVTR, STR construcción admite S/N y *S*/*N*.
  - Potencia baja 1: mínimo 0; requerida en INVA/Formato 4.
  - Relación de transformación: requerida y con estructura numérica de tensiones separadas por `/`.
  - Tipo de inversión: I, II, III o IV.
  - Unidad Constructiva/UC asimilada: obligatoria y con patrón de código `N...`.
  - Mes real: entero entre 1 y 12; AR: 0 o 10.
  - Compartido con alumbrado público: requerido, S/N.
  - Tipo de activo nuevo: TN/TRP/TRT/TRC; tipo de red: A/S; reposición: RT/RC/RA; ubicación: U/R.
  - Porcentaje de uso: requerido, entre 0 y 100; CR y Cantidad: requeridos y mayores que cero.
- `CONCEPT_REGISTRY`: lista de conceptos actualmente cargada.
- `reload_concept_registry()`: reconstruye la lista en sitio a partir de los alias actuales.

#### `src/validations/val_atomics.py`

- `build_atomic_schema_params(df_columns, env)`: recorre `CONCEPT_REGISTRY` y devuelve los `SchemaValidationParams` con las restricciones para columnas presentes.
- `COLUMN_SCHEMES_META`: metadata para exponer la regla de esquema como “Valores Columnas”.

### 6.3 Reglas registradas

Todas las reglas de esta sección implementan `BaseValidation`; sus métodos `validate(df, params)` producen hallazgos indexados. Los objetos `*Params` definen el contrato de configuración de cada regla, y los objetos `*_META` construyen instancias y parámetros para el pipeline.

| Archivo / regla | Parámetros / métodos | Función |
|---|---|---|
| `val_iua_historical_existence_2.py` — Existencia Histórica | `extract_prioritized_series`; `patch_brafo_historical_exceptions`; `validate_asset_inventory_historical_existence`; `IUAHistoricalExistenceValidation.validate`; `IUAReemplazadoHistoricalExistenceValidation` | Consolida candidatos IUA por prioridad y busca en BRA0/INVA previos filtrando operación (BRA0 descarta `N`; INVA admite `S`). Reporta inexistencias como errores solo si hay códigos históricos utilizables para comparar; sin referencias utilizables, genera advertencias de verificación pendiente. Aplica rescates excepcionales para formatos 9 y 10 consultando otros formatos históricos. La variante verifica IUA reemplazado. Incluye aliases de retrocompatibilidad y metadata para BRAFO, INVA e INVTR. |
| `val_iua_uniqueness.py` — IUA Único | `IUAUniquenessValidation.validate`; `IUAUniquenessValidations.validate`; `IUAUniquenessValidationsParams.cross_report_reference` | Evalúa identificadores repetidos en el mismo año y en distintos años; puede cargar pool histórico según tipo de reporte. En la corrida consolidada, `cross_report_reference` añade los IUAs de los otros informes del mismo año para detectar duplicados INVA/INVTR/BRAFO. Normaliza IDs, tiene excepciones ligadas a operación, F7 con “Tramos”/“Apoyos” y FU agregado. La metadata incluye IUA, IUA ajustado e IUA elemento. |
| `val_cantidad_value.py` — Valor Cantidad | `CantidadValueValidation.validate` | En formatos 7, 8 y 12, exige Cantidad = 1 cuando Operación es S y Activo no describe tramos ni canalización. |
| `val_years_consistency.py` — Consistencia de Años | `YearsConsistencyValidation.validate` | Verifica años asociados a cada período según tipo: BRA0 no posterior al año de corte, INVA/INVTR no anterior a su año fiscal/índice, BRAFO coincidente con año o índice. Requiere `Año_Evaluado`. |
| `val_tipoinventario_matches.py` — Correspondencia Tipo Inventario | `TipoInventarioMatchesValidation.validate` | Para IUA hallados retrospectivamente en BRA0/INVA, valida que `Tipo Inventario` pertenezca a la lista permitida para ese origen. Considera operación del registro histórico. |
| `val_numerodeconductores_value.py` — Valor Número de conductores | `NumeroDeConductoresValueValidation.validate` | En formatos 7 y 12, si Activo es “Tramos”, número de conductores debe ser 1, 2 o 3. |
| `val_element_required.py` — Elemento Requerido | `ElementRequiredValidation.validate` | En formatos 6 y 10, requiere código de elemento o IUA elemento cuando FU es menor que 100. |
| `val_afo_rpp_consistency.py` — Consistencia AFO con RPP | `AFOConsistencyWithRPPValidation.validate` | Evalúa campos BRAFO/RCBIAFO/RCNAFO contra RPP: para RPP=1 todos AFO deben ser cero; para RPP=0 no pueden ser todos cero. |
| `val_entrada_real_operacion_consistency.py` — Consistencia Entrada Real en Operación | `EntradaRealOperacionConsistencyValidation.validate` | Si Operación no es S, mes y año real de entrada deben estar vacíos. |
| `val_plan_y_activo_reconocido.py` — Consistencia Plan y Activo Reconocido | `PlanYActivoReconocidoConsistencyValidation.validate` | Para tipo INVA, los campos de plan aprobado y activo reconocido deben valer 1; la implementación contempla INVTR con valor 0 si la regla se ejecuta para ese informe. Solo se evalúan las columnas que estén en la hoja. |
| `val_area_reconocida_correspondence.py` — Correspondencia AreaReconocida | `AreaReconocidaCorrespondenceValidation.validate` | En formatos 4 y 6, cruza UC y área declarada con el maestro UUCC; informa UC inexistente y diferencias numéricas de área (tolerancia `1e-4`). |
| `val_uc_valida.py` — UC Válida | `UCValidaValidation.validate` | Comprueba que Unidad Constructiva/UC asimilada exista en el catálogo UUCC. Si falta fuente, columna o catálogo utilizable, no genera hallazgos. |
| `val_relacion_transformacion_consistency.py` — Consistencia Relación Transformación | `_is_empty`; `_is_filled`; `RelacionTransformacionConsistencyValidation.validate` | Solo en formato 4, compara devanados de la relación con capacidades/potencias y niveles disponibles, valida niveles nominales conocidos (220, 110, 34.5, 13.8 kV) y requiere factores secundarios/terciarios a partir de tres devanados. |
| `val_tipo_inversion_iua_reemplazado.py` — Tipo Inversión vs IUA Reemplazado | `TipoInversionIuaReemplazadoValidation.validate` | Canonicaliza tipos I/II/III/IV y valores 1/2/3/4. I y III exigen IUA reemplazado; II y IV exigen que esté vacío. |
| `val_bahia_linea_transformador_consistency.py` — Consistencia Bahías F6 | `_is_filled_series`; `_normalize_text_series`; `BahiaLineaTransformadorConsistencyValidation.validate` | Solo en formato 6, requiere IUL Línea para descripciones de bahía de línea e IUA Transformador para bahía de transformador. Obtiene descripción desde la hoja o, si hace falta, desde UUCC. |
| `val_inva_fields.py` — Reglas específicas de campos INVA | `InvaFieldsValidation.validate`; `InvaCrossFormatValidation.validate`; `InvaFieldsValidationParams`; `InvaCrossFormatValidationParams` | Valida valores exactos de Tipo Inventario, obligatoriedad y estructura de códigos por formato, rangos y tipo numérico original en campos seleccionados, reglas de salinidad/operación, año de salida y campos de inversión. El año real es obligatorio cuando Operación es S y debe ser un entero no posterior al año evaluado. Contrasta IUS/IUL con hojas básicas y referencias de transformadores de F6. Convierte el enum interno al número literal del formato (4–12) antes de aplicar sus tablas. |
| `val_invtr_fields.py` — Reglas específicas de campos INVTR | `InvtrFieldsValidation.validate`; `InvtrCrossFormatValidation.validate`; `InvtrFieldsValidationParams` | Aplica las definiciones de las hojas oficiales `Campos INVTR N1` y `Campos INVTR N234`: IUA ajustado e IUA elemento con prefijo de 4 caracteres en N1 y 9 en N234, binarios `Incluido en el plan de inversión aprobado` y `Activo Construido y en Operación`, rangos numéricos de RPP/CR/PU/FU/Cantidad/Capacidad/Psn y causa de no ejecución contra `Causas desviación ejecución`. Contrasta el plan con INVA y `IUA remplazado` con BRAFO para tipos I/III. |

#### Matriz de reglas por tipo de reporte

Esta es la composición indicada por `VALIDATIONS_REGISTRY`; las reglas aplicables por formato aún pueden excluirse mediante `applicable_formats`.

| INVA | INVTR | BRAFO | BRA0 |
|---|---|---|---|
| Esquema/Valores Columnas | Esquema/Valores Columnas | Esquema/Valores Columnas | Esquema/Valores Columnas |
| Reglas específicas de campos INVA | Reglas específicas de campos INVTR | Existencia Histórica | Unicidad IUA |
| Referencias entre formatos INVA | Cruces INVTR con INVA/BRAFO | Unicidad IUA | Consistencia de Años |
| Existencia IUA Reemplazado | Existencia Histórica | Valor Cantidad | Número de conductores |
| Unicidad IUA | Unicidad IUA | Consistencia de Años | Valor Cantidad |
| Consistencia de Años | Consistencia de Años | Correspondencia Tipo Inventario | Entrada Real en Operación |
| Número de conductores | Número de conductores | Número de conductores | Plan y Activo Reconocido |
| Valor Cantidad | Valor Cantidad | Elemento Requerido | Correspondencia AreaReconocida |
| Entrada Real en Operación | UC Válida | Consistencia AFO con RPP | UC Válida |
| Plan y Activo Reconocido | Consistencia Relación Transformación | UC Válida | Consistencia Relación Transformación |
| Correspondencia AreaReconocida | Tipo Inversión vs IUA Reemplazado |  | Tipo Inversión vs IUA Reemplazado |
| UC Válida |  |  | Consistencia Bahías F6 |
| Consistencia Relación Transformación |  |  |  |
| Tipo Inversión vs IUA Reemplazado |  |  |  |
| Consistencia Bahías F6 |  |  |  |

La tabla refleja la configuración del registro, no una garantía de que toda regla se ejecute en todos los formatos. Por ejemplo, Cantidad, Número de conductores, Elemento Requerido, Área reconocida, Relación de Transformación y Bahías tienen listas de formatos aplicables.

### 6.4 Interfaz gráfica

#### `src/ui/main_window.py` — `AuditApp`

- `__init__(initial_mode, initial_report_type, source_root, output_path)`: inicializa tema claro, ruta de salida/cronómetro, ventana, controles, señales y reglas iniciales según el modo/recibido por CLI.
- `_setup_window()`: fija título y tamaño, carga icono y tema.
- `_init_ui()`: monta cabecera, navegador de pasos, `QStackedWidget` con las tres páginas, barra inferior y temporizador. Conserva `self.tabs` como alias del stack para código antiguo.
- `_connect_signals()`: conecta cabecera, navegador, páginas y barra inferior con las acciones de la ventana.
- `toggle_theme()`: alterna tema claro/oscuro y actualiza el botón.
- `_on_report_type_changed(_report_type)`: sincroniza las reglas con la unión de informes seleccionados y el nombre de salida.
- `set_inputs_enabled(enabled)`: bloquea/habilita modo, informe, navegador, páginas y barra según el estado del pipeline.
- `on_run_clicked()`: recopila entradas, envía `report_types` junto con `report_type`, crea y conecta `PipelineWorker`, inicia cronómetro e hilo.
- `on_cancel_clicked()`: solicita cancelación cooperativa y ajusta la UI.
- `on_pipeline_finished(success, result_message)`: detiene temporizador, restaura controles y muestra la vista interactiva del reporte o informa error.
- `_update_timer_display()`: actualiza minutos/segundos transcurridos.
- `on_open_excel()`: abre el resultado más reciente o la ruta configurada si existe.
- `on_open_folder()`: abre la carpeta del resultado.
- `on_open_column_config()`: abre `columnas.json` e informa al usuario.

#### `src/ui/components/results_dialog.py`

- `ValidationResultsDialog.__init__(report_path, open_file, open_folder, parent)`: lee las hojas `Resumen`, `Errores` y `Advertencias`, muestra indicadores de cumplimiento y ofrece acciones para abrir el archivo/carpeta.
- `_FindingsTab`: convierte cada tabla de hallazgos a un modelo Qt ordenable, con búsqueda global y filtros por informe y formato.
- `_ResultsFilterProxyModel.set_query(query)`, `set_format_filter(format_name)`, `set_report_filter(report_name)`: actualizan los filtros activos.
- `_ResultsFilterProxyModel.filterAcceptsRow(...)`: acepta filas según texto, informe y formato elegidos.

#### `src/ui/components/header.py` — `HeaderWidget`

- `__init__(parent)`, `_init_ui()`: crean la cabecera con marca, selector de modo, selector de informe, chips de estado de los tres informes, botón de JSON y alternancia de tema.
- `_on_mode_changed(_text)`, `_sync_visibility()`, `_sync_chips()`: sincronizan la visibilidad del selector de informe y las etiquetas INVA/INVTR/BRAFO con el modo elegido.
- `current_report()`: devuelve el informe activo o `CONSOLIDATED_MODE`.
- `selected_report_types()`: devuelve la lista ordenada de informes a procesar.
- `is_consolidated()`: indica si el modo actual es consolidado.
- `set_mode(mode)`: fija el modo desde la UI o los argumentos iniciales.
- `update_theme_button(is_dark)`: ajusta texto/emoji del botón según el tema.
- Señales: `report_changed`, `mode_changed`, `theme_toggled`, `config_clicked`.

#### `src/ui/components/step_navigator.py` — `StepNavigator`

- `__init__(steps, parent)`, `_init_ui(steps)`: dibujan los pasos numerados con título y descripción.
- `set_current(index)`: resalta el paso activo.
- `set_enabled(enabled)`: habilita/deshabilita la navegación durante una auditoría.
- Señal: `step_selected(index)`.

#### `src/ui/components/bottom_bar.py` — `BottomBarWidget`

- `__init__(parent)`, `_init_ui()`: construyen indicadores y botones.
- `set_running_state(running)`: habilita/deshabilita iniciar y cancelar.
- `set_status(text)`: actualiza mensaje de estado.
- `set_progress(percent)`: fija el avance.
- `set_timer_text(text)`: actualiza cronómetro.
- `reset_progress_and_timer()`: pone progreso y cronómetro a cero.
- `enable_open_buttons(enabled)`: habilita/deshabilita apertura de Excel/carpeta.
- Señales: `run_clicked`, `cancel_clicked`, `open_excel_clicked`, `open_folder_clicked`.

#### `src/ui/tabs/tab_general.py` — `GeneralTabWidget`

- `__init__(parent)`, `_init_ui()`: construyen campos para fuentes, UUCC, salida y fechas.
- `_on_source_path_modified(new_path)`: sincroniza `DataPaths.ROOT`, actualiza la ruta sugerida de UUCC y emite señal.
- `_on_browse_uucc_clicked()`: abre selector de archivo Excel UUCC.
- `_on_browse_source_clicked()`: abre selector de carpeta de datos y la convierte en raíz.
- `_on_browse_output_clicked()`: abre selector de destino del reporte.
- `_on_hist_enable_toggled(checked)`: activa/desactiva el período histórico y restablece valores por defecto al desactivarlo.
- `_on_hist_start_changed(val)`: mantiene el fin histórico no menor al inicio.
- `_on_eval_mode_changed(index)`: alterna la UI entre un año y un rango de años.
- `_on_eval_start_changed(val)`: ajusta el fin de evaluación para que no preceda al inicio.
- `_update_source_status(root)`: actualiza el semáforo de libros detectados para INVA, INVTR, BRAFO y UUCC.
- `open_in_explorer(target_path)`: abre archivo/carpeta con el explorador del sistema en Windows; presenta avisos si la ruta no existe o falla la apertura.
- `update_default_output_filename(report_type)`: cambia el nombre predeterminado del libro para un informe o para una lista de informes.
- `get_parameters()`: devuelve rutas y años como diccionario para el trabajador; el modo de año único genera inicio=fin.

#### `src/ui/tabs/tab_formats.py` — `FormatsTabWidget`

- `__init__(parent)`, `_init_ui()`: crean la lista de formatos con checkbox y selector maestro.
- `_on_filter_formats(text)`: filtra visualmente los formatos por nombre y actualiza el contador.
- `_toggle_all_formats(checked)`: marca/desmarca todos los formatos.
- `get_selected_formats()`: devuelve los miembros seleccionados de `Formats`.

#### `src/ui/tabs/tab_rules.py` — `RulesTabWidget`

- `__init__(parent)`, `_init_ui()`: montan controles globales, filtro y contenedor de reglas.
- `update_rules(report_types)`: recrea dinámicamente controles con la unión de reglas de los informes seleccionados; cada etiqueta indica a qué informes aplica.
- `_on_filter_rules(text)`: filtra por etiqueta o columna y actualiza el contador.
- `_toggle_all_rules(checked)`: marca/desmarca reglas visibles, respetando filtro.
- `_toggle_all_details(checked)`: activa/desactiva columnas de detalle visibles.
- `_clear_layout(layout)`: elimina widgets/layouts anteriores de la vista.
- `get_rules_state()`: retorna selección de reglas, detalles y nombres de columnas.

#### `src/widgets.py`

- `PathDropLineEdit.__init__(text, mode, filter_ext, placeholder, parent)`: crea un `QLineEdit` que acepta rutas arrastradas, con modo archivo/carpeta/ambos y filtro de extensiones.
- `PathDropLineEdit.dragEnterEvent(event)`: acepta una ruta candidata y cambia estado visual.
- `PathDropLineEdit.dragMoveEvent(event)`: mantiene la acción de arrastre.
- `PathDropLineEdit.dragLeaveEvent(event)`: limpia el estado visual de arrastre.
- `PathDropLineEdit.dropEvent(event)`: toma la primera ruta local, la adapta al modo, establece el texto y emite `pathChanged`.
- `PathDropLineEdit._is_valid_candidate(local_path)`: verifica existencia, tipo de destino y extensión cuando aplica.
- `PathDropLineEdit._resolve_path_for_mode(raw_path)`: convierte archivo en carpeta para modo folder o construye un nombre de salida al arrastrar carpeta a modo file.
- `PathDropLineEdit._set_drag_active(active)`: refresca el estilo de Qt al cambiar propiedad de arrastre.
- `CardFrame.__init__(parent)`: crea un `QFrame` con clase de estilo `CardFrame`.

#### `src/theme.py`

- `compile_qss(template_qss, custom_vars)`: extrae bloques `:root`, mezcla variables propias/personalizadas, sustituye `var(...)` iterativamente y devuelve QSS compatible con Qt.
- `get_app_stylesheet(theme, custom_vars)`: selecciona variables de tema claro u oscuro y compila `DEFAULT_THEME_CSS`.
- Constantes `CSS_VARIABLES`, `LIGHT_THEME_VARIABLES`, `DARK_THEME_VARIABLES` y `DEFAULT_THEME_CSS`: valores y reglas visuales.

### 6.5 Proceso en segundo plano

#### `src/workers/pipeline_worker.py` — `PipelineWorker`

- `_resolve_report_types(params)`: interpreta `report_types` y el alias consolidado, manteniendo compatibilidad con `report_type`.
- `_add_reference_codes(reference_values, dataframe, column_name, reference_key, numeric=False)`: acumula códigos IUS/IUL normalizados para los cruces.
- `_safe_sheet_name(name)`: adapta nombres como `INVA_formato4_...` al límite de 31 caracteres de Excel.
- `__init__(params)`: conserva los parámetros y estado de cancelación.
- `cancel()`: solicita cancelación cooperativa; el proceso la comprueba entre formatos/reglas.
- `run()`: verifica selecciones, resuelve informes, recarga alias, configura raíz, arma fuentes/rangos y referencias INVA/INVTR, valida que existan los libros requeridos, procesa cada informe y formato con reglas propias, construye `cross_report_reference` para unicidad del mismo año, añade detalles seleccionados, genera resumen y hojas de errores/advertencias/detalle con columna `Informe`, exporta un solo resultado y aplica estilos/filtros. Emite progreso y señal final. Maneja explícitamente `PermissionError` por archivo de salida abierto; otros errores se envían como resultado fallido.
- Señales: `progress_signal(str, float)` informa mensaje/fracción completada; `finished_signal(bool, str)` informa éxito/error y ruta/mensaje.

### 6.6 Utilidades heredadas

#### `src/validation.py`

Este módulo contiene una implementación procedural anterior. El lanzador actual no lo importa. Sus funciones públicas son:

- `val_iua_length(...)`: marca si el IUA tiene una longitud objetivo.
- `validate_iua_existence(...)`: compara una columna IUA de evaluación contra una tabla de referencia.
- `validate_asset_inventory_historical_existence(...)`: valida existencia retrospectiva para un período contra BRA0/INVA.
- `validate_asset_inventory_historical_existence_all_years(...)`: procesa años evaluados por separado y consolida la validación histórica.
- `validate_iua_uniqueness(...)`: marca duplicados dentro del mismo año con excepciones FU de la versión antigua.
- `validate_iua_uniqueness_distinct_years(...)`: marca repeticiones entre años con excepciones FU de esa implementación.
- `patch_brafo_historical_exceptions(...)`: rescata fallos de existencia buscando en formatos históricos alternativos.
- `validate_non_empty_columns(...)`: valida columnas configuradas como no vacías; incluir esa función requiere consultar el código directamente al modificar este módulo heredado.

La aplicación vigente usa las clases y metadatos de `src/validations/` junto a `ValidationEngine`, no este flujo procedural.

#### `main (deprecated).py`

Contiene `main()`, un pipeline antiguo de línea de comandos que recorre formatos, ejecuta validaciones y exporta un libro. No es el punto de entrada actual. El archivo está marcado como obsoleto y sus imports/contrato de retorno corresponden a iteraciones anteriores; no se recomienda usarlo como lanzador de la aplicación.

#### `test.py`

- `run_single_validation_test(file_path)`: carga un Excel de muestra, ejecuta Existencia Histórica en configuración mínima y muestra resultados.
- `test_tipo_inversion_validation()`: comprueba con `assert` las filas de errores esperadas de Tipo Inversión vs IUA Reemplazado.
- `test_bahia_linea_transformador_validation()`: comprueba las filas con error esperadas para la regla de bahías de F6.
- El bloque `if __name__ == "__main__"` corre las dos pruebas y, si existe `./pruebas/BRAFO_ejemplo.xlsx`, ejecuta también la validación de muestra.

## 7. Configuración de datos

### `columnas.json`

Formato principal:

```json
{
  "column_aliases": {
    "IUA": ["IUA ajustado", "IUA"]
  },
  "column_mapping": {}
}
```

- `column_aliases`: relaciona claves del enum `InventoriesColumn` con uno o varios encabezados aceptables. El orden define prioridad para `resolve_column`.
- `column_mapping`: renombrado directo de columnas aplicado por pandas antes de evaluar alias.
- El cargador conserva los aliases predeterminados para las claves omitidas, limpia espacios y elimina duplicados.
- Después de editar el JSON, el pipeline vuelve a cargarlo al iniciar cada auditoría.

### Esquemas `Campos_*.json`

Los archivos de esquema son mapas encabezado→tipo. Se elige N1 vs N234 según el formato: BRAFO usa `Campos_BRAFO_*.json`, INVTR usa `Campos_INVTR_*.json`, y BRA0/INVA usan `Campos_INVA_*.json`. Los esquemas INVTR reproducen los encabezados de las hojas oficiales del libro `2. OR_INVTR_Año6_Rev2.xlsx`. Los tipos preservan identificadores como texto y convierten medidas/cantidades según estén declaradas; columnas duplicadas se conservan solo en su primera aparición. Revisar el esquema junto con los aliases cuando se incorporan columnas nuevas.

## 8. Entradas, salidas y convenciones del Excel

### Fuentes esperadas

- Carpetas de datos con subdirectorios `0. INVA`, `0. INVTR`, `0. BRAFO` y, opcionalmente, `0. BRA0`.
- Nombres de libro calculados por `DataPaths`: `OR_INVA_Año{índice}_Rev2.xlsx`, `OR_INVTR_Año{índice}_Rev2.xlsx`, `OR_BRAFO_Año{índice}_Rev2.xlsx` y `OR_BRA0_Año{índice}.xlsx`.
- Se aceptan también libros en la raíz o con prefijo numérico (`1. `, `2. `, `3. `); una ambigüedad se informa en lugar de elegir un archivo arbitrariamente.
- Una hoja por miembro de `Formats`, con el nombre literal del enum. INVTR y BRAFO usan formatos 4–12.
- Catálogo opcional/requerido para reglas de UUCC: `UUCC.xlsx` o la ruta especificada en la interfaz.

### Libro generado

- `Resumen`: informes evaluados, archivos, rango evaluado, fecha, formatos, registros y conteos de hallazgos/cumplimiento.
- `Errores` y `Advertencias`: informe, archivo, hoja/formato, fila original, campo, valor encontrado, valor esperado, regla, tipo, severidad y detalle.
- `Detalle por formato` y `Detalle por campo`: conteos de registros/hallazgos agrupados por informe y formato/campo.
- Una hoja de datos por informe y formato: `INVA_formato4_...`, `INVTR_formato4_...`, `BRAFO_formato4_...`, etc.
- Las hojas con contenido incluyen filtros de Excel.
- La aplicación presenta al terminar un resumen con registros analizados, errores, advertencias y cumplimiento, junto con tablas interactivas filtrables por texto, informe y formato.
- `ESTADO_VALIDACION`: empieza en `CUMPLE`; un error produce `NO CUMPLE`, una advertencia puede producir `REVISAR` si no existe un error.
- `DETALLE_ERRORES`: mensajes de las reglas detectadas, concatenados cuando hay varios.
- Las columnas detalladas opcionales tienen `CUMPLE` o el estado de fallo de la regla.
- Las columnas internas de seguimiento anual se eliminan antes de exportar.
- Los nombres de hoja se recortan a 31 caracteres, límite de Excel.

### Pruebas unitarias

Las reglas y el pipeline se prueban sin modificar libros fuente con:

```powershell
py -3 -m compileall -q .
py -3 -m unittest discover -s tests -v
```

La suite cubre reglas INVA, reglas INVTR y sus cruces, rutas con prefijo numérico, unicidad entre informes del mismo año, carga de inventarios y una ejecución consolidada que genera un solo Excel con hojas por informe/formato. Estas pruebas no sustituyen una auditoría manual con los libros reales.

## 9. Página independiente `exports/index.html`

Este archivo no está conectado con el pipeline CREG. Es un mini-juego estático de Tres en Raya:

- HTML define el tablero 3×3, estado y botón de reinicio.
- CSS define colores, distribución y efectos.
- JavaScript declara `cells`, `statusText`, `restartBtn`, `winConditions`, `options`, `currentPlayer` y `running`.
- `initGame()`: registra listeners de celdas y reinicio y presenta el turno inicial.
- `cellClicked()`: ignora celdas ocupadas/partida terminada, actualiza la celda y comprueba resultado.
- `updateCell(cell, index)`: guarda la marca actual y actualiza la visualización.
- `changePlayer()`: alterna X/O y actualiza el texto de estado.
- `checkWinner()`: evalúa las ocho combinaciones ganadoras, declara ganador o empate, o cambia turno.
- `restartGame()`: reinicia tablero, jugador y estado.
- Al final se invoca `initGame()`.

## 10. Observaciones operativas y límites conocidos del repositorio

- El punto de entrada visual es `launcher.py`; este abre el asistente `main.py`. Para CLI o depuración se puede llamar directamente a `main.py`.
- En modo consolidado, los años evaluados deben contar con INVA, INVTR y BRAFO. La falta de cualquiera de esos libros se reporta antes de ejecutar reglas.
- El directorio de datos predeterminado en el código se originó en un entorno concreto. Debe validarse al instalar en otro equipo; la interfaz permite seleccionar otra raíz.
- `get_data()` usa mensajes de consola y retorna DataFrame vacío cuando falla la lectura en modo normal; INVA e INVTR se leen con `strict=True`, por lo que una hoja ausente se reporta como error. Si no se genera una hoja para un formato vacío, el pipeline lo omite.
- Algunas reglas intertablas requieren un catálogo UUCC legible; sin sus columnas reconocibles no producen hallazgos.
- `PipelineWorker.cancel()` es cooperativo: no interrumpe a la fuerza una lectura de Excel o una regla que ya esté ejecutándose.
- La carpeta `exports/` contiene resultados previos, no debe tratarse como carpeta de fuentes de inventario.
- Los `.pyc` en `__pycache__` y las entradas de bytecode para módulos ausentes no equivalen a código fuente mantenido.
- `requirements.txt` está en la raíz; no hay configuración de empaquetado ni instalador adicional.

## 11. Glosario

| Término | Significado en el proyecto |
|---|---|
| **BRA0** | Inventario/base inicial que sirve de referencia histórica. |
| **INVA** | Inventario anual de inversiones/adiciones. |
| **INVTR** | Informe de inversiones transformadas; se audita junto con INVA y BRAFO en el modo consolidado. |
| **BRAFO** | Inventario/reporte de activos fuera de operación sometido a auditoría. |
| **Modo consolidado** | Ejecución única de INVA + INVTR + BRAFO que produce un solo Excel con hojas por informe/formato. |
| **IUA** | Identificador de activo al que se aplican reglas de longitud, existencia y unicidad. |
| **IUL / IUS** | Identificadores de línea/subestación utilizados en ciertos formatos. |
| **UUCC / UC** | Unidad Constructiva; puede contrastarse con el catálogo maestro. |
| **FU** | Fracción de costo; algunas reglas de unicidad y obligatoriedad la usan como condición. |
| **N1 / N234** | Grupos de formatos que determinan esquemas y longitud del IUA. |
| **Hallazgo** | Instancia de `ValidationFailure`, con fila, regla, mensaje y severidad. |
| **Metadata de regla** | `RuleMetadata` que enlaza una validación con la UI y su constructor de parámetros. |
