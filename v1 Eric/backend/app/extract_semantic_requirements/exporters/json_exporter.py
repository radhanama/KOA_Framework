from app.core.io_utils import write_json


def export_semantic_requirements_json(path, payload: dict) -> None:
    write_json(path, payload)
