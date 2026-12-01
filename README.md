# Validador CREG de inventarios

Aplicación de escritorio Python/PyQt5 para auditar **INVA, INVTR y BRAFO** en una sola ejecución. El modo consolidado —el predeterminado— corre los tres informes con sus reglas propias y entrega **un único Excel** con hojas por informe/formato y un resumen global. También existe el modo individual para auditar un solo informe.

## Preparación

Requiere Python 3.10 o posterior y Windows para los lanzadores `.bat`/`.vbs`.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Para leer Excel antiguo `.xls`, instala además `xlrd`. Los archivos `.xlsx` usan `openpyxl`.

## Ejecutar

Forma recomendada:

```powershell
py -3 launcher.py
```

También puedes abrir `CREG_Validator.bat` o `CREG Validator Launcher.vbs`. El launcher usa `.venv` si existe; si no, usa `py -3`. El acceso directo `CREG Validator.lnk` continúa apuntando al `.vbs`, por lo que no es necesario regenerarlo.

Para abrir directamente el asistente principal:

```powershell
py -3 main.py --mode consolidated
```

`main.py` admite además `--mode individual --report-type INVTR`, `--source-root` y `--output`.

## Cómo funciona la interfaz

El launcher muestra primero una pantalla de bienvenida con:

1. **Consolidado (recomendado):** ejecuta INVA + INVTR + BRAFO en una sola corrida.
2. **Individual:** permite elegir INVA, INVTR, BRAFO o BRA0.
3. Carpeta de fuentes y ruta del Excel de salida, con semáforo de libros detectados.
4. Acceso directo a `config/columnas.json`.

Después se abre un asistente por tarjetas con tres pasos:

| Paso | Contenido |
|---|---|
| **1. Fuentes y parámetros** | Carpeta raíz, Excel de salida, UUCC, años históricos y años a validar. Muestra `✓/✗` para INVA, INVTR, BRAFO y UUCC. |
| **2. Formatos a evaluar** | Hojas 4 a 12 del reportero. INVTR y BRAFO trabajan con formatos 4–12. |
| **3. Reglas y columnas** | Unión de reglas de los informes seleccionados; cada regla indica en su tooltip a qué informes aplica. |

La cabecera permite cambiar entre modo consolidado e individual, alternar tema claro/oscuro y editar los alias de columnas. El tema inicial es claro.

## Estructura de fuentes

En modo consolidado se espera esta estructura:

```text
<raíz>\
   0. INVA\OR_INVA_Año1_Rev2.xlsx
   0. INVA\OR_INVA_Año2_Rev2.xlsx
   ...
   0. INVTR\OR_INVTR_Año1_Rev2.xlsx
   0. INVTR\OR_INVTR_Año2_Rev2.xlsx
   ...
   0. BRAFO\OR_BRAFO_Año1_Rev2.xlsx
   0. BRAFO\OR_BRAFO_Año2_Rev2.xlsx
   ...
   0. BRA0\OR_BRA0_Año0.xlsx        (referencia histórica)
   UUCC.xlsx                        (catálogo opcional/requerido según regla)
```

El cargador también acepta que los libros estén directamente en la raíz o con prefijo numérico, por ejemplo `1. OR_INVTR_Año6_Rev2.xlsx`. Si hay más de una coincidencia ambigua, la aplicación lo reporta en lugar de elegir arbitrariamente.

Los años se indexan desde 2020 como año 0; el libro `Año6` corresponde a 2026. En modo consolidado, el rango evaluado debe tener los tres libros (INVA, INVTR y BRAFO) para cada año solicitado. La lectura de INVA e INVTR es estricta: si falta una hoja seleccionada, se informa el error en vez de continuar con una tabla vacía.

## Reporte de salida

Se genera un archivo nuevo, por defecto `exports/Reporte_Consolidado_INVA_INVTR_BRAFO.xlsx`. El Excel fuente nunca se usa como destino. El libro consolidado contiene:

1. `Resumen`: informes evaluados, archivos, rango, fecha, hojas, registros, errores, advertencias, registros correctos y porcentaje de cumplimiento.
2. `Errores` y `Advertencias`: detalle con **Informe**, archivo, hoja/formato, fila original, campo, valor, valor esperado, regla, tipo, severidad y mensaje.
3. `Detalle por formato` y `Detalle por campo`: conteos agrupados por informe.
4. Una hoja por informe y formato: `INVA_formato4_UC_...`, `INVTR_formato4_UC_...`, `BRAFO_formato4_UC_...`, etc.

Al terminar, la aplicación muestra una vista interactiva con filtros por **Informe**, **Formato** y texto de búsqueda, además de indicadores globales. Las hojas del Excel incluyen filtros y estilos.

## Reglas por informe

- **INVA:** campos propios del plan de inversión, referencias IUS/IUL contra formatos 2 y 3, consistencia de años, unicidad de IUA, valores de cantidad/número de conductores, relación de transformación, bahías F6 y reglas de UUCC cuando hay catálogo.
- **INVTR:** campos definidos en las hojas oficiales `Campos INVTR N1` y `Campos INVTR N234`: IUA ajustado e IUA elemento, binarios `Incluido en el plan de inversión aprobado` y `Activo Construido y en Operación`, rango de RPP/CR/PU/FU/Cantidad/Capacidad/Psn, causa de no ejecución contra la hoja `Causas desviación ejecución`, `IUA remplazado` según tipo de inversión y cruces con INVA/BRAFO.
- **BRAFO:** esquemas propios, existencia histórica, unicidad, consistencia de años, elemento requerido, consistencia AFO/RPP y UC válida.
- **Unicidad entre informes:** en la corrida consolidada se comparan los IUAs del mismo año entre INVA, INVTR y BRAFO, además de la unicidad histórica entre años.

Las definiciones se tomaron de los tres libros oficiales de `FORMATOS INVA, INVRT, BRAFO`; el identificador correcto usado por el motor es `INVTR`.

## Configuración y mantenimiento

- `config/columnas.json`: nombres alternativos de columnas y mapeo de renombrado. Se edita desde el launcher o la cabecera y se recarga en cada ejecución.
- `config/Campos_INVA_N1.json`, `config/Campos_INVA_N234.json`: esquemas para INVA/BRA0.
- `config/Campos_INVTR_N1.json`, `config/Campos_INVTR_N234.json`: esquemas para INVTR.
- `config/Campos_BRAFO_N1.json`, `config/Campos_BRAFO_N234.json`: esquemas para BRAFO.
- `src/config_validations.py`: registro maestro de reglas por informe.
- `src/validations/`: implementaciones de reglas.
- `src/workers/pipeline_worker.py`: pipeline consolidado, referencias cruzadas y exportación.
- `src/ui/`: asistente por pasos, cabecera, barra inferior y visor de resultados.
- `launcher.py`: launcher visual de inicio.

Para agregar una regla, implementa una clase `BaseValidation`, crea su `RuleMetadata` y regístrala bajo el tipo de reporte correspondiente. Si necesita contexto adicional, añade campos a su dataclass y constrúyelos desde `build_params` usando el `env` del pipeline.

La descripción detallada de módulos y métodos está en [DOCUMENTACION.md](./DOCUMENTACION.md).

## Pruebas

```powershell
py -3 -m compileall -q .
py -3 -m unittest discover -s tests -v
```

La suite incluye pruebas de rutas INVA/INVTR/BRAFO, reglas INVTR, unicidad entre informes del mismo año y una ejecución consolidada que genera un solo Excel sin modificar los archivos fuente.

## Limitaciones conocidas

- Sin catálogo UUCC legible, las reglas que lo requieren generan advertencias o no presentan la comparación como verificada.
- Si una hoja de referencia del propio libro falta, la regla correspondiente informa que no puede verificar el cruce; no lo marca como conforme.
- `PipelineWorker.cancel()` es cooperativo: no interrumpe a la fuerza una lectura de Excel o una regla en ejecución.
- `main (deprecated).py` corresponde a un flujo antiguo y no es el punto de entrada actual.
