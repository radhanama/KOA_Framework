def validate_semantic_bridge_payload(payload: dict) -> list[str]:
    errors: list[str] = []
    for key in ("job_id", "semantic_requirements_job_id", "criteria", "signatures", "mappings", "conditions"):
        if key not in payload:
            errors.append(f"Missing key: {key}")
    return errors
