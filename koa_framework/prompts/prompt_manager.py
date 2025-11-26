"""
Gerenciador de prompts para LLM.

Centraliza o carregamento e gestão de prompts a partir de arquivos de template.
Segue o princípio Single Responsibility do SOLID.
"""

import os
from pathlib import Path
from typing import Dict, Optional


class PromptManager:
    """Gerencia prompts para LLM a partir de templates."""
    
    def __init__(self, prompts_dir: Optional[Path] = None):
        """
        Inicializa o gerenciador de prompts.
        
        Args:
            prompts_dir: Diretório com os templates de prompts.
                        Se None, usa o diretório padrão do framework.
        """
        if prompts_dir is None:
            # Diretório padrão: koa_framework/prompts/templates
            prompts_dir = Path(__file__).parent / "templates"
        
        self.prompts_dir = Path(prompts_dir)
        self._cache: Dict[str, str] = {}
    
    def get_prompt(self, name: str, **kwargs) -> str:
        """
        Obtém um prompt formatado.
        
        Args:
            name: Nome do arquivo de prompt (sem extensão .txt)
            **kwargs: Variáveis para substituição no template
        
        Returns:
            Prompt formatado com as variáveis substituídas
        """
        template = self._load_template(name)
        return template.format(**kwargs)
    
    def _load_template(self, name: str) -> str:
        """
        Carrega template de prompt do disco (com cache).
        
        Args:
            name: Nome do arquivo (sem extensão)
        
        Returns:
            Conteúdo do template
        """
        if name in self._cache:
            return self._cache[name]
        
        # Tenta .txt primeiro, depois .md
        for ext in ['.txt', '.md']:
            file_path = self.prompts_dir / f"{name}{ext}"
            if file_path.exists():
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    self._cache[name] = content
                    return content
        
        raise FileNotFoundError(
            f"Template de prompt '{name}' não encontrado em {self.prompts_dir}"
        )
    
    def clear_cache(self):
        """Limpa o cache de templates."""
        self._cache.clear()
