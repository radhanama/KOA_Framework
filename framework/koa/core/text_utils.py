import re
from pathlib import Path
from unicodedata import normalize


def slugify(value: str) -> str:
    normalized = normalize("NFKD", value)
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii")
    lowered = normalized if not ascii_only else ascii_only
    lowered = lowered.lower()
    lowered = re.sub(r"[^a-z0-9]+", "_", lowered)
    lowered = re.sub(r"_+", "_", lowered).strip("_")
    return lowered or "item"


def derive_contract_id_from_path(path: Path) -> str:
    match = re.search(r"(\d{3})_(\d{4})", path.stem.lower())
    if match:
        return f"contract_ocs_{match.group(1)}_{match.group(2)}"
    return f"contract_{slugify(path.stem)}"
