from pydantic import BaseModel

from app.core.models.common import ProviderName


class ProviderDefinition(BaseModel):
    id: ProviderName
    label: str
    enabled: bool = True
