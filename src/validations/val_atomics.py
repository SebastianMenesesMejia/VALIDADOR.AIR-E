from src.validation_system import RuleMetadata
from src.schema_validation import SchemaValidation, SchemaValidationParams
from src.field_concept import CONCEPT_REGISTRY


def build_atomic_schema_params(df_columns: list[str], env: dict) -> SchemaValidationParams:
	"""
	Inspecciona las columnas presentes en la pestaña actual y construye
	las restricciones para todos los alias encontrados en el catálogo.
	"""
	active_constraints = []
	for concept in CONCEPT_REGISTRY:
		constraints = concept.build_constraints(df_columns, env)
		if constraints:
			active_constraints.extend(constraints)

	return SchemaValidationParams(constraints=active_constraints)


COLUMN_SCHEMES_META = RuleMetadata(
	label='Valores Columnas',
  default_col='Valores Columnas',
  rule_class=SchemaValidation,
  build_params=lambda env: build_atomic_schema_params(env["df_cols"], env)
)
