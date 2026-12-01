from src.validations.val_iua_historical_existence_2 import IuaHistoricalExistenceValidator
from src.asset_inventories import AssetInventoriesCollection

def run_single_validation_test(file_path: str):
    """
    Ejecuta una sola validación (Existence) contra un archivo para pruebas rápidas.
    """
    print(f"\n--- PRUEBA SIMPLE: VALIDACIÓN EXISTENCIA ---")
    print(f"Archivo: {file_path}")
    
    # Configuración mínima para la prueba
    test_config = {
        "eval_start": 2020,
        "hist_start": 2000,
        "hist_end": 2019,
        "report_type": "BRAFO"
    }

    # Cargar inventarios
    try:
        inventories = AssetInventoriesCollection()
        inventories.add_file(file_path)
    except Exception as e:
        print(f"ERROR al cargar inventarios: {e}")
        return

    # Inicializar validador
    validator = IuaHistoricalExistenceValidator()

    # Ejecutar
    try:
        results_df = validator.execute(inventories, test_config)
        
        # Mostrar resultados
        print(f"\nResultados de la validación:")
        print(results_df.head())
        print(f"\nFilas con errores: {len(results_df[results_df['es_valido'] == False])}")
        
    except Exception as e:
        print(f"ERROR al ejecutar validación: {e}")

def test_tipo_inversion_validation():
    import pandas as pd
    from src.validations.val_tipo_inversion_iua_reemplazado import (
        TipoInversionIuaReemplazadoValidation,
        TipoInversionIuaReemplazadoValidationParams
    )

    print("\n--- PRUEBA UNITARIA: Tipo Inversión vs IUA Remplazado ---")
    data = {
        'Tipo inversión': ['I', 'I', 'II', 'II', 'III', 'III', 'IV', 'IV', '1', '2', 'None'],
        'IUA remplazado': ['IUA001', '', '', 'IUA002', 'IUA003', None, '', 'IUA004', 'IUA005', 'IUA006', '']
    }
    df = pd.DataFrame(data)
    validator = TipoInversionIuaReemplazadoValidation()
    failures = validator.validate(df, TipoInversionIuaReemplazadoValidationParams())

    failed_rows = [f.row_index for f in failures]
    print(f"Filas con error detectadas: {failed_rows}")
    for f in failures:
        print(f"  Fila {f.row_index}: {f.message}")

    expected_failed_rows = [1, 3, 5, 7, 9]
    assert failed_rows == expected_failed_rows, f"Esperado {expected_failed_rows}, pero se obtuvo {failed_rows}"
    print("✅ Prueba de consistencia Tipo Inversión vs IUA Remplazado superada con éxito.")

def test_bahia_linea_transformador_validation():
    import pandas as pd
    from src.validations.val_bahia_linea_transformador_consistency import (
        BahiaLineaTransformadorConsistencyValidation,
        BahiaLineaTransformadorConsistencyValidationParams
    )

    print("\n--- PRUEBA UNITARIA: Consistencia Bahías F6 (Línea / Transformador) ---")
    data = {
        'Descripción UC': [
            'Bahía de Línea 115 kV',            # 0: OK (IUL lleno)
            'BAHÍA DE LÍNEA',                   # 1: ERROR (IUL vacío)
            'Bahia de Transformador 220 kV',     # 2: OK (IUA Trafo lleno)
            'BAHÍA DE TRANSFORMADOR',           # 3: ERROR (IUA Trafo vacío)
            'Celda de Protección Interruptor',  # 4: OK (no aplica)
        ],
        'IUL Línea': ['IUL-001', '', '', '', ''],
        'IUA Transformador': ['', '', 'TR-999', None, '']
    }
    df = pd.DataFrame(data)
    validator = BahiaLineaTransformadorConsistencyValidation()
    failures = validator.validate(df, BahiaLineaTransformadorConsistencyValidationParams())

    failed_rows = [f.row_index for f in failures]
    print(f"Filas con error detectadas: {failed_rows}")
    for f in failures:
        print(f"  Fila {f.row_index}: {f.message}")

    expected_failed_rows = [1, 3]
    assert failed_rows == expected_failed_rows, f"Esperado {expected_failed_rows}, pero se obtuvo {failed_rows}"
    print("✅ Prueba de consistencia Bahías F6 superada con éxito.")

# Ejecutar prueba
if __name__ == "__main__":
    test_tipo_inversion_validation()
    test_bahia_linea_transformador_validation()

    # Ruta de prueba (reemplaza con tu archivo real)
    # Nota: Asegúrate de tener el archivo en la ubicación correcta
    test_file = "./pruebas/BRAFO_ejemplo.xlsx" 
    
    import os
    if not os.path.exists(test_file):
        print(f"\nArchivo de prueba opcional NO encontrado: {test_file}")
    else:
        run_single_validation_test(test_file)
