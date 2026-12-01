"""
Módulo de Gestión Dinámica de Configuración de Columnas y Alias CREG.

Permite cargar, actualizar y abrir el archivo de configuración JSON ('config/columnas.json')
para que los usuarios puedan modificar los nombres esperados de las columnas o agregar
nuevos alias sin necesidad de recompilar el ejecutable.
"""

import os
import sys
import json
from pathlib import Path
from lib.paths import DataPaths

# Diccionario maestro de valores por defecto (respaldo estricto)
DEFAULT_COLUMN_ALIASES: dict[str, list[str]] = {
    "ACTIVO": ["Activo"],
    "ACTIVO_RECONOCIDO": ["ActivoReconocido"],
    "ANO": ["Año"],
    "ANO_ENTRADA_OPERACION": ["Año entrada operación"],
    "ANO_REAL_ENTRADA_OPERACION": ["Año real entrada operación"],
    "ANO_SALIDA_OPERACION": ["Año salida operación", "Año salida operación.1"],
    "AR": ["AR"],
    "AREA_ESPECIAL": ["Área especial"],
    "AREA_RECONOCIDA": ["AreaReconocida", "Área reconocida", "ÁreaReconocida", "Area reconocida"],
    "BRAFO": ["BRAFO"],
    "BRAFO_N2": ["BRAFO N2"],
    "BRAFO_N3": ["BRAFO N3"],
    "BRAFO_N4": ["BRAFO N4"],
    "BRAFO_TNT": ["BRAFO TNT"],
    "CANTIDAD": ["Cantidad"],
    "CAPACIDAD": ["Capacidad"],
    "CODIGO_DANE": ["Código Dane"],
    "CODIGO_ELEMENTO": ["Código elemento"],
    "CODIGO_TRANSFORMADOR": ["Código transformador"],
    "COMPARTIDO_CON_ALUMBRADO_PUBLICO": ["Compartido con Alumbrado público"],
    "CR": ["CR"],
    "DESCRIPCION_UC": ["Descripción UC", "Descripcion UC", "Descripción de la UC", "Descripcion de la UC", "Descripción", "Descripcion"],
    "FACTOR_SECUNDARIO": ["FactorSecundario"],
    "FACTOR_TERCIARIO": ["FactorTerciario"],
    "FRACCION_COSTO": ["FU", "Fracción costo"],
    "GRUPO_CALIDAD": ["Grupo calidad"],
    "INCLUIDO_EN_EL_PLAN_DE_INVERSION": ["Incluido en el plan de inversión"],
    "INCLUIDO_EN_EL_PLAN_DE_INVERSION_APROBADO": ["Incluido en el plan de inversión aprobado"],
    "IUA": ["IUA ajustado", "IUA"],
    "IUA_ELEMENTO": ["IUA elemento"],
    "IUA_PROVISIONAL": ["IUA provisional"],
    "IUA_REEMPLAZADO": ["IUA remplazado", "IUA reemplazado", "IUA Remplazado", "IUA Reemplazado"],
    "IUA_TRANSFORMADOR": ["IUA Transformador", "UIA Transformador", "IUA transformador", "UIA transformador", "IUA_Transformador", "UIA_Transformador"],
    "IUL": ["IUL"],
    "IUL_LINEA": ["IUL Línea", "IUL Linea", "IUL línea", "IUL linea", "IUL_Línea", "IUL_Linea"],
    "IUS": ["IUS"],
    "LATITUD": ["Latitud"],
    "LONGITUD": ["Longitud"],
    "MES_REAL_ENTRADA_OPERACION": ["Mes real entrada operación"],
    "NIVEL_ALTA": ["Nivel alta"],
    "NIVEL_BAJA_1": ["Nivel baja 1"],
    "NIVEL_BAJA_2": ["Nivel baja 2"],
    "NIVEL_BAJA_3": ["Nivel baja 3"],
    "NUMERO_DE_CONDUCTORES": ["Numero de conductores", "Cantidad de conductores"],
    "NUMERO_DE_FASES": ["Número de fases"],
    "OBSERVACIONES": ["Observaciones"],
    "OPERACION": ["Operación"],
    "PORCENTAJE_USO": ["Porcentaje de uso", "PU"],
    "POTENCIA_BAJA_1": ["Potencia baja 1"],
    "POTENCIA_BAJA_2": ["Potencia baja 2"],
    "POTENCIA_BAJA_3": ["Potencia baja 3"],
    "RCBIAFO": ["RCBIAFO"],
    "RCBIAFO_N2": ["RCBIAFO N2"],
    "RCBIAFO_N3": ["RCBIAFO N3"],
    "RCBIAFO_N4": ["RCBIAFO N4"],
    "RCBIAFO_TNT": ["RCBIAFO TNT"],
    "RCNAFO": ["RCNAFO"],
    "RCNAFO_N2": ["RCNAFO N2"],
    "RCNAFO_N3": ["RCNAFO N3"],
    "RCNAFO_N4": ["RCNAFO N4"],
    "RCNAFO_TNT": ["RCNAFO TNT"],
    "RELACION_TRANSFORMACION": ["Relación Transformación", "Relacion Transformacion", "Relación de transformación", "Relacion de transformacion"],
    "RPP": ["RPP"],
    "SALINIDAD": ["Salinidad"],
    "SOBREPUESTO": ["Sobrepuesto"],
    "STR_CONSTRUCCION": ["STR construcción"],
    "TIPO_ACTIVO_NUEVO": ["Tipo activo nuevo"],
    "TIPO_DE_RED": ["Tipo de red"],
    "TIPO_DE_REPOSICION": ["Tipo de reposición"],
    "TIPO_INVENTARIO": ["Tipo Inventario", "Tipo de Inventario", "Tipo inventario"],
    "TIPO_INVERSION": ["Tipo inversión", "Tipo Inversión", "Tipo inversion", "Tipo Inversion"],
    "UBICACION": ["Ubicación"],
    "UC_ASIMILADA": ["UC asimilada"],
    "UC_ESPECIAL": ["UC especial"],
    "UNIDAD_CONSTRUCTIVA": ["Unidad Constructiva"],
}

# Variable en memoria del mapeo de renombrado directo de columnas
_CURRENT_COLUMN_MAPPING: dict[str, str] = {}


def get_config_file_path() -> Path:
    """Retorna la ruta hacia el archivo columnas.json."""
    return Path(DataPaths.get_columns_config_path())


def ensure_columns_config_exists() -> Path:
    """Verifica que el archivo columnas.json exista. Si no existe, lo crea con los valores por defecto."""
    config_path = get_config_file_path()
    if not config_path.exists():
        config_path.parent.mkdir(parents=True, exist_ok=True)
        initial_data = {
            "column_aliases": DEFAULT_COLUMN_ALIASES,
            "column_mapping": {}
        }
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(initial_data, f, ensure_ascii=False, indent=2)
    return config_path


def load_columns_config() -> tuple[dict[str, list[str]], dict[str, str]]:
    """Lee el archivo columnas.json y actualiza en tiempo de ejecución:
    1. Los valores de InventoriesColumn (lib.enums).
    2. El diccionario de renombrado directo column_mapping.
    3. El registro CONCEPT_REGISTRY (src.field_concept).

    Soporta formato con claves 'column_aliases' y 'column_mapping',
    o formato directo tipo diccionario simple { "COLUMNA": ["alias1", "alias2"] }.
    """
    global _CURRENT_COLUMN_MAPPING

    config_path = ensure_columns_config_exists()
    aliases_data: dict[str, list[str]] = {}
    mapping_data: dict[str, str] = {}

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)

        if isinstance(raw_data, dict):
            if "column_aliases" in raw_data:
                aliases_data = raw_data.get("column_aliases", {})
                mapping_data = raw_data.get("column_mapping", {})
            else:
                # Si el usuario editó un JSON plano de columnas
                aliases_data = {k: v for k, v in raw_data.items() if k != "column_mapping"}
                mapping_data = raw_data.get("column_mapping", {})
    except Exception as e:
        print(f"Error al leer {config_path}: {e}. Se utilizarán los valores por defecto.")
        aliases_data = DEFAULT_COLUMN_ALIASES
        mapping_data = {}

    # Normalizar que todos los valores de alias sean listas de strings
    normalized_aliases: dict[str, list[str]] = {}
    for col_key, val in DEFAULT_COLUMN_ALIASES.items():
        user_val = aliases_data.get(col_key, val)
        if isinstance(user_val, str):
            normalized_aliases[col_key] = [user_val]
        elif isinstance(user_val, list):
            # Eliminar duplicados preservando orden
            seen = set()
            clean_list = []
            for item in user_val:
                item_str = str(item).strip()
                if item_str and item_str not in seen:
                    seen.add(item_str)
                    clean_list.append(item_str)
            normalized_aliases[col_key] = clean_list if clean_list else val
        else:
            normalized_aliases[col_key] = val

    # Guardar mapeo de renombrado directo
    _CURRENT_COLUMN_MAPPING = mapping_data if isinstance(mapping_data, dict) else {}

    # 1. Actualizar miembros de InventoriesColumn en lib.enums
    try:
        from lib.enums import InventoriesColumn
        for member_name, aliases in normalized_aliases.items():
            if hasattr(InventoriesColumn, member_name):
                member = getattr(InventoriesColumn, member_name)
                member._value_ = aliases
    except Exception as e:
        print(f"Alerta actualizando InventoriesColumn: {e}")

    # 2. Recargar catálogo de conceptos de campos (FieldConcept) si ya fue importado
    try:
        import sys
        if "src.field_concept" in sys.modules:
            from src.field_concept import reload_concept_registry
            reload_concept_registry()
    except Exception as e:
        print(f"Alerta recargando CONCEPT_REGISTRY: {e}")

    return normalized_aliases, _CURRENT_COLUMN_MAPPING


def get_column_mapping() -> dict[str, str]:
    """Retorna el mapeo de nombres de columnas configurado por el usuario."""
    return _CURRENT_COLUMN_MAPPING.copy()


def open_columns_config_in_editor() -> bool:
    """Abre el archivo columnas.json en el editor de texto predeterminado del sistema (ej. Notepad)."""
    config_path = ensure_columns_config_exists()
    abs_path = str(config_path.resolve())

    try:
        if sys.platform == "win32":
            os.startfile(abs_path)
            return True
        elif sys.platform == "darwin":
            import subprocess
            subprocess.Popen(["open", abs_path])
            return True
        else:
            import subprocess
            subprocess.Popen(["xdg-open", abs_path])
            return True
    except Exception as e:
        print(f"Error al abrir archivo de configuración: {e}")
        return False


def open_config_folder() -> bool:
    """Abre la carpeta 'config' en el Explorador de archivos del sistema."""
    config_path = ensure_columns_config_exists()
    folder_path = str(config_path.parent.resolve())

    try:
        if sys.platform == "win32":
            os.startfile(folder_path)
            return True
        elif sys.platform == "darwin":
            import subprocess
            subprocess.Popen(["open", folder_path])
            return True
        else:
            import subprocess
            subprocess.Popen(["xdg-open", folder_path])
            return True
    except Exception as e:
        print(f"Error al abrir carpeta de configuración: {e}")
        return False
