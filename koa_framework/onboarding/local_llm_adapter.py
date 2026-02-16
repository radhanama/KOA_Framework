"""
Local LLM Adapter para KOA Framework.

Permite usar modelos LLM locais como drop-in replacement para Gemini API.

When use_ollama=True (default), delegates to koa_framework.llm.OllamaModel
which uses the HTTP API and runs on GPU via llama.cpp.

When use_ollama=False, uses HuggingFace transformers directly (CPU/GPU).
"""

import os
import logging
from typing import Optional
from pathlib import Path


logger = logging.getLogger(__name__)


class LocalLLMAdapter:
    """
    Adapter que permite usar LLM local no lugar do Gemini.
    
    Suporta:
    - Ollama (GPU via llama.cpp HTTP) — default, delegates to OllamaModel
    - HuggingFace (CPU/GPU via transformers)
    
    Interface compatível com genai.GenerativeModel do Gemini.
    """
    
    def __init__(
        self, 
        model_name: str = "qwen2.5:3b",
        force_cpu: bool = False,
        use_ollama: bool = True
    ):
        self.model_name = model_name
        self.force_cpu = force_cpu
        self.use_ollama = use_ollama
        self._ollama_model = None  # OllamaModel instance (lazy)
        self._llm = None
        self._model = None
        self._tokenizer = None
        self._device = None
        
        if use_ollama:
            logger.info(f"🚀 Inicializando Ollama: {model_name}")
            logger.info("  🎮 Usando GPU via Ollama")
        else:
            logger.info(f"🤖 Inicializando HuggingFace: {model_name}")
            if force_cpu:
                logger.info("  💻 Modo CPU forçado")

    def _get_ollama_model(self):
        """Lazy-init of the canonical OllamaModel."""
        if self._ollama_model is None:
            from koa_framework.llm.ollama_model import OllamaModel
            self._ollama_model = OllamaModel(model_name=self.model_name)
        return self._ollama_model
    
    @property
    def llm(self):
        """Lazy loading do modelo HuggingFace."""
        if self._llm is None:
            import torch
            from transformers import AutoTokenizer, AutoModelForCausalLM
            
            logger.info(f"📥 Carregando modelo HuggingFace: {self.model_name}")
            
            if self.force_cpu or not torch.cuda.is_available():
                device = "cpu"
                logger.info("  💻 Usando CPU")
            else:
                device = "cuda"
                logger.info("  🚀 Usando GPU")
            
            self._tokenizer = AutoTokenizer.from_pretrained(
                self.model_name, trust_remote_code=True
            )
            self._model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                torch_dtype=torch.float32 if device == "cpu" else torch.float16,
                trust_remote_code=True,
                device_map=device,
            )
            self._device = device
            self._llm = True
            logger.info("✅ Modelo carregado com sucesso")
        
        return self._llm
    
    def generate_content(self, prompt: str, **kwargs) -> 'GeneratedResponse':
        """Interface compatível com genai.GenerativeModel.generate_content()."""
        if self.use_ollama:
            resp = self._get_ollama_model().generate_content(prompt, **kwargs)
            return GeneratedResponse(text=resp.text)
        
        # HuggingFace path
        _ = self.llm
        temperature = kwargs.get('temperature', 0.7)
        max_tokens = kwargs.get('max_output_tokens', 2000)
        text = self._generate_text(prompt=prompt, temperature=temperature, max_tokens=max_tokens)
        return GeneratedResponse(text=text)
    
    def generate(self, prompt: str, system_prompt: str = None, temperature: float = 0.7, max_tokens: int = 2000) -> str:
        """Método direto de geração (compatibilidade com LocalLLM)."""
        if system_prompt:
            full_prompt = f"{system_prompt}\n\n{prompt}"
        else:
            full_prompt = prompt

        if self.use_ollama:
            resp = self._get_ollama_model().generate_content(full_prompt)
            return resp.text
        
        # HuggingFace path
        _ = self.llm
        return self._generate_text(prompt=full_prompt, temperature=temperature, max_tokens=max_tokens)
    
    def _generate_text(self, prompt: str, temperature: float = 0.7, max_tokens: int = 2000) -> str:
        """Geração interna usando HuggingFace."""
        import torch
        
        inputs = self._tokenizer(prompt, return_tensors="pt").to(self._device)
        with torch.no_grad():
            outputs = self._model.generate(
                **inputs,
                max_new_tokens=max_tokens,
                temperature=temperature,
                do_sample=temperature > 0,
                pad_token_id=self._tokenizer.eos_token_id,
            )
        generated_ids = outputs[0][inputs['input_ids'].shape[1]:]
        return self._tokenizer.decode(generated_ids, skip_special_tokens=True).strip()

    def generate_knowledge(self, text_content: str, prompt_template: str | None = None) -> str:
        """Generate knowledge representation from text content."""
        if prompt_template:
            prompt = prompt_template.format(content=text_content)
            return self.generate(prompt)

        system_prompt = """You are a knowledge extraction system.
    Convert the given text into a structured knowledge representation in Prolog format.
    Extract entities, relationships, and attributes."""

        prompt = f"""Convert the following text into Prolog facts:

    {text_content}

    Output only valid Prolog facts."""

        return self.generate(prompt, system_prompt=system_prompt)


class GeneratedResponse:
    """Mock de resposta do Gemini para compatibilidade."""
    
    def __init__(self, text: str):
        self.text = text
        self._text = text
    
    def __str__(self):
        return self.text


def create_local_llm_model(
    model_name: str = "Qwen/Qwen2.5-3B-Instruct",
    force_cpu: bool = True
) -> LocalLLMAdapter:
    """Factory para criar modelo LLM local."""
    return LocalLLMAdapter(model_name=model_name, force_cpu=force_cpu)
