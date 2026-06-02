from pydantic import BaseModel

from koa.core.models.common import ProviderName


class ProviderDefinition(BaseModel):
    id: ProviderName
    label: str
    enabled: bool = True
