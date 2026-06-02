from abc import ABC, abstractmethod
from pathlib import Path

from koa.features.multiple_data_sources.schemas import SourceFileItem


class BaseDataSourceAdapter(ABC):
    @abstractmethod
    def list_files(self, path: Path) -> list[SourceFileItem]:
        raise NotImplementedError
