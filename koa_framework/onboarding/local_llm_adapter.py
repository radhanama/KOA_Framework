"""
Local LLM Adapter para KOA Framework.

Permite usar modelos LLM locais (HuggingFace) como drop-in replacement
para Gemini API nos módulos de onboarding e competency.
"""

import os
import logging
from typing import Optional
from pathlib import Path


logger = logging.getLogger(__name__)


class LocalLLMAdapter:
    """
    Adapter que permite usar LLM local no lugar do Gemini.
    
    Interface compatível com genai.GenerativeModel do Gemini.
    """
    
    def __init__(
        self, 
        model_name: str = "Qwen/Qwen2.5-3B-Instruct",
        force_cpu: bool = True
    ):
        """
        Inicializa adapter com LocalLLM.
        
        Args:
            model_name: Nome do modelo HuggingFace
            force_cpu: Força uso de CPU mesmo se GPU disponível
        """
        self.model_name = model_name
        self.force_cpu = force_cpu
        self._llm = None
        
        logger.info(f"🤖 Inicializando LocalLLM: {model_name}")
        if force_cpu:
            logger.info("  💻 Modo CPU forçado")
    
    @property
    def llm(self):
        """Lazy loading do modelo."""
        if self._llm is None:
            # Import aqui para evitar importar se não for usar
            import sys
            project_root = Path(__file__).parent.parent.parent.parent
            if str(project_root) not in sys.path:
                sys.path.insert(0, str(project_root))
            
            from app.search_engines.koa.llm.local_llm import LocalLLM
            
            logger.info(f"📥 Carregando modelo: {self.model_name}")
            self._llm = LocalLLM(
                model_name=self.model_name,
                force_cpu=self.force_cpu
            )
            logger.info("✅ Modelo carregado")
        
        return self._llm
    
    def generate_content(self, prompt: str, **kwargs) -> 'GeneratedResponse':
        """
        Gera conteúdo usando LLM local.
        
        Interface compatível com genai.GenerativeModel.generate_content()
        
        Args:
            prompt: Prompt para geração
            **kwargs: Argumentos adicionais (ignorados por compatibilidade)
        
        Returns:
            Objeto compatível com response do Gemini
        """
        # Extrai parâmetros de geração se fornecidos
        temperature = kwargs.get('temperature', 0.7)
        max_tokens = kwargs.get('max_output_tokens', 2000)
        
        # Gera usando LLM local
        text = self.llm.generate(
            prompt=prompt,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        # Retorna objeto compatível
        return GeneratedResponse(text=text)


class GeneratedResponse:
    """Mock de resposta do Gemini para compatibilidade."""
    
    def __init__(self, text: str):
        self.text = text
        self._text = text  # Gemini usa ambos
    
    def __str__(self):
        return self.text


def create_local_llm_model(
    model_name: str = "Qwen/Qwen2.5-3B-Instruct",
    force_cpu: bool = True
) -> LocalLLMAdapter:
    """
    Factory para criar modelo LLM local.
    
    Args:
        model_name: Nome do modelo HuggingFace (padrão: Qwen2.5-3B, balanço qualidade/velocidade)
        force_cpu: Força uso de CPU
    
    Returns:
        LocalLLMAdapter pronto para usar
    """
    return LocalLLMAdapter(model_name=model_name, force_cpu=force_cpu)
