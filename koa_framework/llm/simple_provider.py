"""
Simple LLM Provider wrapper for TextToPrologJob
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class SimpleLLMProvider:
    """
    Simple wrapper for LLM providers (Ollama, Gemini, etc.)
    
    Provides a unified interface for text generation.
    """
    
    def __init__(self, provider_type: str = "ollama", model: str = "qwen2.5:3b", **kwargs):
        """
        Initialize LLM provider.
        
        Args:
            provider_type: Type of provider ('ollama', 'gemini', etc.)
            model: Model name
            **kwargs: Additional provider-specific parameters
        """
        self.provider_type = provider_type.lower()
        self.model = model
        self.kwargs = kwargs
        
        if self.provider_type == "ollama":
            self._init_ollama()
        elif self.provider_type == "gemini":
            self._init_gemini()
        else:
            raise ValueError(f"Unsupported provider: {provider_type}")
    
    def _init_ollama(self):
        """Initialize Ollama provider"""
        try:
            import ollama
            ollama.list()  # Test connection
            self.ollama = ollama
            logger.info(f"Ollama provider initialized with model: {self.model}")
        except Exception as e:
            raise RuntimeError(f"Failed to initialize Ollama: {e}")
    
    def _init_gemini(self):
        """Initialize Gemini provider"""
        try:
            import google.generativeai as genai
            api_key = self.kwargs.get('api_key')
            if not api_key:
                raise ValueError("Gemini requires 'api_key' parameter")
            genai.configure(api_key=api_key)
            self.gemini = genai.GenerativeModel(self.model)
            logger.info(f"Gemini provider initialized with model: {self.model}")
        except Exception as e:
            raise RuntimeError(f"Failed to initialize Gemini: {e}")
    
    def generate(self, prompt: str, **kwargs) -> str:
        """
        Generate text from prompt.
        
        Args:
            prompt: Input prompt
            **kwargs: Additional generation parameters
            
        Returns:
            Generated text
        """
        if self.provider_type == "ollama":
            return self._generate_ollama(prompt, **kwargs)
        elif self.provider_type == "gemini":
            return self._generate_gemini(prompt, **kwargs)
    
    def _generate_ollama(self, prompt: str, **kwargs) -> str:
        """Generate using Ollama"""
        try:
            response = self.ollama.generate(
                model=self.model,
                prompt=prompt,
                **kwargs
            )
            return response.get('response', '')
        except Exception as e:
            logger.error(f"Ollama generation error: {e}")
            raise
    
    def _generate_gemini(self, prompt: str, **kwargs) -> str:
        """Generate using Gemini"""
        try:
            response = self.gemini.generate_content(prompt, **kwargs)
            return response.text
        except Exception as e:
            logger.error(f"Gemini generation error: {e}")
            raise
