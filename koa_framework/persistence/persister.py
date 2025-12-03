from abc import ABC, abstractmethod
from typing import Dict, Any

class Persister(ABC):
    """
    Abstract base class for persistence mechanisms.
    """

    @abstractmethod
    def save(self, document_id: str, content: str) -> None:
        """
        Save knowledge content for a document.
        
        :param document_id: Unique identifier for the document.
        :param content: The knowledge content to persist.
        """
        pass

    @abstractmethod
    def load(self, document_id: str) -> str:
        """
        Load knowledge content for a specific document.
        
        :param document_id: Unique identifier for the document.
        :return: The knowledge content.
        """
        pass

    @abstractmethod
    def load_all(self) -> Dict[str, str]:
        """
        Load all knowledge content.
        
        :return: Dictionary mapping document IDs to their knowledge content.
        """
        pass

    @abstractmethod
    def exists(self, document_id: str) -> bool:
        """
        Check if knowledge exists for a document.
        
        :param document_id: Unique identifier for the document.
        :return: True if exists, False otherwise.
        """
        pass
