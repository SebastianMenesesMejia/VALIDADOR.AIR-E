import pandas as pd
from lib.enums import FORMATS_N1, Formats, AssetInventoryType, InventoriesColumn
from dataclasses import dataclass, field
from typing import Any, Callable
from src.schema_validation import ColumnConstraint
from src.validation_system import Severity

@dataclass
class FieldConcept:
	"""
	Representa un concepto de negocio regulatorio.
	Agrupa todos sus nombres posibles y genera el ColumnConstraint respectivo.
	"""
	concept_id: str
	aliases: list[str] | Callable[[], list[str]]
	constraint_factory: Callable[[str, dict], ColumnConstraint]
	description: str = ""

	def get_aliases(self) -> list[str]:
		if callable(self.aliases):
			return self.aliases()
		return self.aliases

	def build_constraints(self, df_columns: list[str], env: dict) -> list[ColumnConstraint]:
		"""
		Busca todos los alias que existan en df_columns y genera
		un ColumnConstraint independiente para cada uno de ellos.
		"""
		matched_cols = [alias for alias in self.get_aliases() if alias in df_columns]

		return [self.constraint_factory(col, env) for col in matched_cols]


TIPO_INVENTARIO_ALLOWED_VALUES = {
	"BRA0": ['CRI', 'CRIN', 'CRINR', 'CRIFO'],
	"INVA": ['BRAEN', 'INVA', 'INVTR'],
	"INVTR": ['INVTR', 'BRAEN'],
	"BRAFO": ['CRI', 'CRIN', 'CRINR', 'CRIFO', 'BRAEN', 'INVA', 'INVTR'],
}

# INVTR comparte la semántica de campos de INVA (plan de inversión aprobado),
# aunque se reporte en un libro propio.
INVA_FAMILY_TYPES = (AssetInventoryType.INVA.value, AssetInventoryType.INVTR.value)

def build_concept_registry() -> list[FieldConcept]:
	return [
	# --- Regla 1: Identificador de Línea o Subestación (IUX) ---
	FieldConcept(
		concept_id="IUX",
		aliases=InventoriesColumn.IUL.value + InventoriesColumn.IUL_LINEA.value + InventoriesColumn.IUS.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			max_len=4,
			error_msg="Debe ser numérico y tener exactamente 4 dígitos."
		)
	),

	# --- Regla 2: Identificador Único de Activo (IUA) Requerido ---
	FieldConcept(
		concept_id="IUA_REQUERIDO",
		aliases=InventoriesColumn.IUA.value + InventoriesColumn.IUA_PROVISIONAL.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			exact_len=10 if env.get("current_format") and env["current_format"].name in FORMATS_N1 else 12,
			required=env["report_type"] not in INVA_FAMILY_TYPES or col == "IUA",
			error_msg="Longitud debe ser 10 caracteres para N1 o 12 para N234."
		)
	),

	# --- Regla 3: Tipo Inventario ---
	FieldConcept(
		concept_id="TIPO_INVENTARIO",
		aliases=InventoriesColumn.TIPO_INVENTARIO.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=True,
			allowed_values=TIPO_INVENTARIO_ALLOWED_VALUES.get(env["report_type"], [])
		)
	),

	# --- Regla 32: Valores Estrictamente Mayores a 0 ---
	FieldConcept(
		concept_id="CAPACIDAD",
		aliases=InventoriesColumn.CAPACIDAD.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=(env["report_type"] in INVA_FAMILY_TYPES and env["current_format"].value == Formats.formato4_UC_transformadores.value),
			custom_predicate=lambda s: pd.to_numeric(s, errors='coerce') <= 0,
			error_msg=f"[{col}] debe ser numérico y mayor a 0."
		)
	),

	# --- Regla 5: Binarios Numéricos Requerido (0 o 1) ---
	FieldConcept(
		concept_id="BINARIO_NUMERICO_REQUIRED",
		aliases=InventoriesColumn.INCLUIDO_EN_EL_PLAN_DE_INVERSION.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=[0, 1],
			required=True,
			error_msg="Solo se admiten los valores 0 o 1."
		)
	),

	FieldConcept(
		concept_id="RPP",
		aliases=InventoriesColumn.RPP.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=env["report_type"] not in INVA_FAMILY_TYPES,
			min_val=0 if env["report_type"] in INVA_FAMILY_TYPES else None,
			max_val=1 if env["report_type"] in INVA_FAMILY_TYPES else None,
			allowed_values=(
				None
				if env["report_type"] in INVA_FAMILY_TYPES
				else [0, 1]
			),
			error_msg="RPP debe estar entre 0 y 1."
		)
	),

	# --- Regla 6: Año entre 1900 y 2028 ---
	FieldConcept(
		concept_id="ANO_ENTRADA_OPERACIÓN",
		aliases=InventoriesColumn.ANO_ENTRADA_OPERACION.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=(env["report_type"] != AssetInventoryType.BRAFO.value),
			is_integer=True,
			min_val=1900,
			max_val=2028
		)
	),

	# --- Regla 7: Año salida operación ---
	FieldConcept(
		concept_id="ANO_SALIDA_OPERACION",
		aliases=InventoriesColumn.ANO_SALIDA_OPERACION.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			# En BRA0 e INVA debe estar vacío; en BRAFO es obligatorio
			must_be_empty=(env.get("report_type") in [AssetInventoryType.BRA0.value, *INVA_FAMILY_TYPES], Severity.WARNING),
			required=(env.get("report_type") == AssetInventoryType.BRAFO.value, Severity.ERROR),
			error_msg="En BRA0 e INVA este campo no debe contener información."
		)
	),

	# --- Regla 8: Valores Estrictamente Mayores o Iguales a 0
	FieldConcept(
		concept_id="AREA_O_NIVEL_BAJA",
		aliases=InventoriesColumn.AREA_ESPECIAL.value + InventoriesColumn.NIVEL_BAJA_1.value + InventoriesColumn.NIVEL_BAJA_2.value + InventoriesColumn.NIVEL_BAJA_3.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			min_val=0
		)
	),

	# --- Regla 9: Binarios Numéricos (0 o 1) ---
	FieldConcept(
		concept_id="BINARIO_NUMERICO",
		aliases=InventoriesColumn.INCLUIDO_EN_EL_PLAN_DE_INVERSION_APROBADO.value + InventoriesColumn.ACTIVO_RECONOCIDO.value + InventoriesColumn.UC_ESPECIAL.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=[0, 1]
		)
	),

	# --- Regla 10: Requerido ---
	FieldConcept(
		concept_id="REQUERIDO",
		aliases=InventoriesColumn.CODIGO_TRANSFORMADOR.value + InventoriesColumn.OBSERVACIONES.value + InventoriesColumn.GRUPO_CALIDAD.value + InventoriesColumn.NUMERO_DE_FASES.value + InventoriesColumn.CODIGO_DANE.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=True
		)
	),

	# --- Regla 11: Valor uniforme (0-1) ---
	FieldConcept(
		concept_id="UNIFORME",
		aliases=InventoriesColumn.FACTOR_SECUNDARIO.value + InventoriesColumn.FACTOR_TERCIARIO.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			min_val=0,
			max_val=1
		)
	),

	# --- Regla 12: Fracción costo (0-100)
	FieldConcept(
		concept_id="FRACCION_COSTO",
		aliases=InventoriesColumn.FRACCION_COSTO.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=True,
			allowed_values=[100] if env["current_format"].value in [
				Formats.formato7_UC_lineas.value,
				Formats.formato8_UC_eq_linea.value, 
				Formats.formato10_CC.value
			] else None,
			custom_predicate = lambda s: ~((pd.to_numeric(s, errors='coerce') > 0) & (pd.to_numeric(s, errors='coerce') <= 100)),
			error_msg=f"Debe ser numérico, mayor a 0 y menor o igual a 100."
		)
	),

	# --- Regla 13: Identificador Único de Activo (IUA) ---
	FieldConcept(
		concept_id="IUA",
		aliases=InventoriesColumn.IUA_REEMPLAZADO.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			exact_len=10 if env.get("current_format") and env["current_format"].name in FORMATS_N1 else 12,
			error_msg="Longitud debe ser 10 caracteres para N1 o 12 para N234."
		)
	),

	# --- Regla 14: IUA de Transformador ---
	FieldConcept(
		concept_id="IUA_TRANSFORMADOR",
		aliases=InventoriesColumn.IUA_TRANSFORMADOR.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			exact_len=12
		)
	),

	# --- Regla 15: Latitud ---
	FieldConcept(
		concept_id="LATITUD",
		aliases=InventoriesColumn.LATITUD.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			min_val=-4.29,
			max_val=12.46,
			regex=r"^-?[0-9]{1,2}[,.]?[0-9]{2,}$",
			custom_predicate=lambda s: pd.to_numeric(s, errors='coerce').abs().astype(str).str.replace(r'\.0$', '', regex=True).str.replace('.', '', regex=False).str.len() < 4,
			error_msg=f"[{col}] debe contar mínimo con 4 digitos incluyendo decimales."
		)
	),

	# --- Regla 16: Longitud ---
	FieldConcept(
		concept_id="LONGITUD",
		aliases=InventoriesColumn.LONGITUD.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			min_val=-79.02,
			max_val=66.85,
			regex=r"^-?[0-9]{1,2}[,.]?[0-9]{2,}$",
			custom_predicate=lambda s: pd.to_numeric(s, errors='coerce').abs().astype(str).str.replace(r'\.0$', '', regex=True).str.replace('.', '', regex=False).str.len() < 4,
			error_msg=f"Debe contar mínimo con 4 digitos incluyendo decimales."
		) if env["report_type"] != AssetInventoryType.BRAFO.value else ColumnConstraint(col_name=col)
	),

	# --- Regla 17: Nivel Alta ---
	FieldConcept(
		concept_id="NIVEL_ALTA",
		aliases=InventoriesColumn.NIVEL_ALTA.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=[3, 4, 5],
			required=(env["report_type"] in INVA_FAMILY_TYPES and env["current_format"].value == Formats.formato4_UC_transformadores.value)
		)
	),
	
	# --- Regla 18: Número de Conductores ---
	FieldConcept(
		concept_id="NUMERO_CONDUCTORES",
		aliases=InventoriesColumn.NUMERO_DE_CONDUCTORES.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=True,
			allowed_values=[0, 1, 2, 3, 4, 5]
		)
	),

	# --- Regla 19: Banderas Sí / No (S o N) ---
	FieldConcept(
		concept_id="FLAG_SN",
		aliases=InventoriesColumn.OPERACION.value + InventoriesColumn.SALINIDAD.value + InventoriesColumn.SOBREPUESTO.value + InventoriesColumn.STR_CONSTRUCCION.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=(
				["S", "N", "*S*", "*N*"]
				if env["report_type"] in INVA_FAMILY_TYPES
				and col in InventoriesColumn.STR_CONSTRUCCION.value
				else ["S", "N"]
			),
			error_msg="Solo se admiten los valores 'S' o 'N'."
		)
	),

	# --- Regla 20: Valores Mayores o Iguales a 0 Requerido ---
	FieldConcept(
		concept_id="POTENCIA_BAJA",
		aliases=InventoriesColumn.POTENCIA_BAJA_1.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=(env["report_type"] in INVA_FAMILY_TYPES and env["current_format"].value == Formats.formato4_UC_transformadores.value),
			min_val=0
		)
	),

	# --- Regla 21: Relación de Transformación ---
	FieldConcept(
		concept_id="RELACION_TRANSFORMACION",
		aliases=InventoriesColumn.RELACION_TRANSFORMACION.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=True,
			regex=r"\b[0-9]+[\.\,]?[0-9]*\/[0-9]+[\.\,]?[0-9]*(\/[0-9]+[\.\,]?[0-9]*)*\b"
		)
	),

	# --- Regla 22: Tipo de Inversión ---
	FieldConcept(
		concept_id="TIPO_INVERSION",
		aliases=InventoriesColumn.TIPO_INVERSION.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=["I", "II", "III", "IV"],
			error_msg="Solo se admiten los valores 'I', 'II', 'III' O 'IV'."
		)
	),

	# --- Regla 23: Código de Unidad Constructiva (UC) ---
	FieldConcept(
		concept_id="UNIDAD_CONSTRUCTIVA",
		aliases=InventoriesColumn.UNIDAD_CONSTRUCTIVA.value + InventoriesColumn.UC_ASIMILADA.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			regex=r"(?i)\bN[0-9][A-Z]{1,}\d+\b",
			required=True,
			error_msg="Estructura de código de Unidad Constructiva no válida según formato CREG."
		)
	),
	
	# --- Regla 24: Mes (número) ---
	FieldConcept(
		concept_id="MES_NUMERO",
		aliases=InventoriesColumn.MES_REAL_ENTRADA_OPERACION.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			is_integer=True,
			min_val=1,
			max_val=12
		)
	),
	
	# --- Regla 25: AR ---
	FieldConcept(
		concept_id="AR",
		aliases=InventoriesColumn.AR.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=[0, 10]
		)
	),
	
	# --- Regla 26: Banderas Sí / No (S o N) Requerido ---
	FieldConcept(
		concept_id="FLAG_SN",
		aliases=InventoriesColumn.COMPARTIDO_CON_ALUMBRADO_PUBLICO.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=["S", "N"],
			required=True,
			error_msg="Solo se admiten los valores 'S' o 'N'."
		)
	),

	# --- Regla 27: Tipo Activo Nuevo ---
	FieldConcept(
		concept_id="TIPO_ACTIVO_NUEVO",
		aliases=InventoriesColumn.TIPO_ACTIVO_NUEVO.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=["TN", "TRP", "TRT", "TRC"],
		)
	),
	
	# --- Regla 28: Tipo de Red ---
	FieldConcept(
		concept_id="TIPO_RED",
		aliases=InventoriesColumn.TIPO_DE_RED.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=["A", "S"],
		)
	),
	
	# --- Regla 29: Tipo de Reposición ---
	FieldConcept(
		concept_id="TIPO_REPOSICION",
		aliases=InventoriesColumn.TIPO_DE_REPOSICION.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=["RT", "RC", "RA"],
		)
	),
	
	# --- Regla 30: Ubicación ---
	FieldConcept(
		concept_id="UBICACION",
		aliases=InventoriesColumn.UBICACION.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			allowed_values=["U", "R"],
		)
	),

	# --- Regla 31: Porcentaje (0-100) Requerido ---
	FieldConcept(
		concept_id="PORCENTAJE_REQUERIDO",
		aliases=InventoriesColumn.PORCENTAJE_USO.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=True,
			min_val=0,
			max_val=100
		)
	),

	# --- Regla 4: Valores Estrictamente Mayores a 0 ---
	FieldConcept(
		concept_id="MAYORQUECERO_REQUERIDO",
		aliases=InventoriesColumn.CR.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=True,
			custom_predicate=lambda s: pd.to_numeric(s, errors='coerce') <= 0,
			error_msg="Debe ser numérico y mayor a 0."
		)
	),

	# --- Regla 46: Cantidad ---
	FieldConcept(
		concept_id="CANTIDAD_REQUERIDO",
		aliases=InventoriesColumn.CANTIDAD.value,
		constraint_factory=lambda col, env: ColumnConstraint(
			col_name=col,
			required=True,
			custom_predicate=lambda s: pd.to_numeric(s, errors='coerce') <= 0,
			error_msg="Debe ser numérico y mayor a 0."
		)
	),
	]


CONCEPT_REGISTRY: list[FieldConcept] = build_concept_registry()


def reload_concept_registry():
	"""Actualiza en caliente CONCEPT_REGISTRY con los alias actuales de columnas."""
	CONCEPT_REGISTRY[:] = build_concept_registry()

