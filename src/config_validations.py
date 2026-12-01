from lib.enums import AssetInventoryType

from src.validations.val_iua_historical_existence_2 import (
	EXISTENCIA_HISTORICA_2_META as EXISTENCIA_HISTORICA_META,
	EXISTENCIA_HISTORICA_INVA_META
)
from src.validations.val_iua_uniqueness import IUA_UNIQUENESS_META

from src.validations.val_atomics import (
  COLUMN_SCHEMES_META
)
from src.validations.val_cantidad_value import CANTIDAD_VALUE_META
from src.validations.val_years_consistency import YEARS_CONSISTENCY_META
from src.validations.val_tipoinventario_matches import TIPOINVENTARIO_MATCHES_META
from src.validations.val_numerodeconductores_value import NUMERODECONDUCTORES_VALUE_META
from src.validations.val_element_required import ELEMENT_REQUIRED_META
from src.validations.val_afo_rpp_consistency import AFO_CONSISTENCY_WITH_RPP_META
from src.validations.val_entrada_real_operacion_consistency import ENTRADA_REAL_OPERACION_CONSISTENCY_META
from src.validations.val_plan_y_activo_reconocido import PLAN_Y_ACTIVO_RECONOCIDO_META
from src.validations.val_area_reconocida_correspondence import AREA_RECONOCIDA_CORRESPONDENCE_META
from src.validations.val_uc_valida import UC_VALIDA_META
from src.validations.val_relacion_transformacion_consistency import RELACION_TRANSFORMACION_CONSISTENCY_META
from src.validations.val_tipo_inversion_iua_reemplazado import TIPO_INVERSION_IUA_REEMPLAZADO_META
from src.validations.val_bahia_linea_transformador_consistency import BAHIA_LINEA_TRANSFORMADOR_CONSISTENCY_META
from src.validations.val_inva_fields import INVA_CROSS_FORMAT_META, INVA_FIELDS_META
from src.validations.val_invtr_fields import INVTR_CROSS_FORMAT_META, INVTR_FIELDS_META

# =========================================================================
# DICCIONARIO MAESTRO (REGISTRO POR TIPO DE REPORTE)
# =========================================================================
VALIDATIONS_REGISTRY = {
	AssetInventoryType.BRAFO.value: {
		"column_schemes": COLUMN_SCHEMES_META,
		"existence": EXISTENCIA_HISTORICA_META,
		"iua_uniqueness": IUA_UNIQUENESS_META,
		"cantidad_value": CANTIDAD_VALUE_META,
		"years_consistency": YEARS_CONSISTENCY_META,
		"tipoinventario_matches": TIPOINVENTARIO_MATCHES_META,
    "noconductores_values": NUMERODECONDUCTORES_VALUE_META,
    "element_required": ELEMENT_REQUIRED_META,
    "afo_rpp_consistency": AFO_CONSISTENCY_WITH_RPP_META,
    "uc_valida": UC_VALIDA_META
	},
	AssetInventoryType.INVA.value: {
		"column_schemes": COLUMN_SCHEMES_META,
		"inva_fields": INVA_FIELDS_META,
		"inva_cross_format": INVA_CROSS_FORMAT_META,
		"existence": EXISTENCIA_HISTORICA_INVA_META,
		"iua_uniqueness": IUA_UNIQUENESS_META,
		"years_consistency": YEARS_CONSISTENCY_META,
    "noconductores_values": NUMERODECONDUCTORES_VALUE_META,
    "cantidad_value": CANTIDAD_VALUE_META,
    "entrada_real_operacion_consistency": ENTRADA_REAL_OPERACION_CONSISTENCY_META,
    "plan_y_activo_reconocido": PLAN_Y_ACTIVO_RECONOCIDO_META,
    "area_reconocida_correspondence": AREA_RECONOCIDA_CORRESPONDENCE_META,
    "uc_valida": UC_VALIDA_META,
    "relacion_transformacion_consistency": RELACION_TRANSFORMACION_CONSISTENCY_META,
    "tipo_inversion_iua_reemplazado": TIPO_INVERSION_IUA_REEMPLAZADO_META,
    "bahia_linea_transformador_consistency": BAHIA_LINEA_TRANSFORMADOR_CONSISTENCY_META
	},
	AssetInventoryType.INVTR.value: {
		"column_schemes": COLUMN_SCHEMES_META,
		"invtr_fields": INVTR_FIELDS_META,
		"invtr_cross_format": INVTR_CROSS_FORMAT_META,
		"existence": EXISTENCIA_HISTORICA_INVA_META,
		"iua_uniqueness": IUA_UNIQUENESS_META,
		"years_consistency": YEARS_CONSISTENCY_META,
		"noconductores_values": NUMERODECONDUCTORES_VALUE_META,
		"cantidad_value": CANTIDAD_VALUE_META,
		"uc_valida": UC_VALIDA_META,
		"relacion_transformacion_consistency": RELACION_TRANSFORMACION_CONSISTENCY_META,
		"tipo_inversion_iua_reemplazado": TIPO_INVERSION_IUA_REEMPLAZADO_META
	},
	AssetInventoryType.BRA0.value: {
		"column_schemes": COLUMN_SCHEMES_META,
    "iua_uniqueness": IUA_UNIQUENESS_META,
		"years_consistency": YEARS_CONSISTENCY_META,
    "noconductores_values": NUMERODECONDUCTORES_VALUE_META,
    "cantidad_value": CANTIDAD_VALUE_META,
    "entrada_real_operacion_consistency": ENTRADA_REAL_OPERACION_CONSISTENCY_META,
    "plan_y_activo_reconocido": PLAN_Y_ACTIVO_RECONOCIDO_META,
    "area_reconocida_correspondence": AREA_RECONOCIDA_CORRESPONDENCE_META,
    "uc_valida": UC_VALIDA_META,
    "relacion_transformacion_consistency": RELACION_TRANSFORMACION_CONSISTENCY_META,
    "tipo_inversion_iua_reemplazado": TIPO_INVERSION_IUA_REEMPLAZADO_META,
    "bahia_linea_transformador_consistency": BAHIA_LINEA_TRANSFORMADOR_CONSISTENCY_META
	}
}
