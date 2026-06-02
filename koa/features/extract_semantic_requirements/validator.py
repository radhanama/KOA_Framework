from koa.features.extract_semantic_requirements.canonical_schema import CANONICAL_TOP_LEVEL_KEYS


def validate_semantic_requirements_payload(payload: dict) -> list[str]:
    errors: list[str] = []
    for key in CANONICAL_TOP_LEVEL_KEYS:
        if key not in payload:
            errors.append(f"Missing key: {key}")
    return errors
