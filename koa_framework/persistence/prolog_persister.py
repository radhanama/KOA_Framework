from koa_framework.persistence.persister import Persister
from typing import Dict
import os

class PrologPersister(Persister):
    """
    Persister implementation that stores knowledge as Prolog files.
    """

    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def save(self, document_id: str, content: str) -> None:
        """
        Save knowledge content as a Prolog file.
        """
        prolog_filename = f"{document_id}_ontology.pl"
        prolog_filepath = os.path.join(self.output_dir, prolog_filename)
        
        with open(prolog_filepath, 'w') as f:
            f.write(content)

    def load(self, document_id: str) -> str:
        """
        Load knowledge content from a Prolog file.
        """
        prolog_filename = f"{document_id}_ontology.pl"
        prolog_filepath = os.path.join(self.output_dir, prolog_filename)
        
        if not os.path.exists(prolog_filepath):
            raise FileNotFoundError(f"Prolog file not found: {prolog_filepath}")
        
        with open(prolog_filepath, 'r') as f:
            return f.read()

    def load_all(self) -> Dict[str, str]:
        """
        Load all Prolog knowledge files.
        """
        all_knowledge = {}
        
        if not os.path.exists(self.output_dir):
            return all_knowledge
        
        for filename in os.listdir(self.output_dir):
            if filename.endswith("_ontology.pl"):
                document_id = filename.replace("_ontology.pl", "")
                filepath = os.path.join(self.output_dir, filename)
                with open(filepath, 'r') as f:
                    all_knowledge[document_id] = f.read()
        
        return all_knowledge

    def exists(self, document_id: str) -> bool:
        """
        Check if a Prolog file exists for the document.
        """
        prolog_filename = f"{document_id}_ontology.pl"
        prolog_filepath = os.path.join(self.output_dir, prolog_filename)
        return os.path.exists(prolog_filepath)

    def get_file_paths(self) -> list:
        """
        Get all Prolog file paths (for backward compatibility).
        """
        file_paths = []
        
        if not os.path.exists(self.output_dir):
            return file_paths
        
        for filename in os.listdir(self.output_dir):
            if filename.endswith("_ontology.pl"):
                filepath = os.path.join(self.output_dir, filename)
                file_paths.append(filepath)
        
        return file_paths
