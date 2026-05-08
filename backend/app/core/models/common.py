from typing import Literal

from pydantic import BaseModel


ProviderName = Literal["gemini", "openai", "anthropic"]


class AppStatus(BaseModel):
    status: str
    app_name: str
    version: str
