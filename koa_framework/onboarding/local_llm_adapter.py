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
    
    Suporta:
    - HuggingFace (CPU/GPU via transformers)
    - Ollama (GPU via servidor local)
    
    Interface compatível com genai.GenerativeModel do Gemini.
    """
    
    def __init__(
        self, 
        model_name: str = "qwen2.5:3b",  # Nome do modelo no formato Ollama
        force_cpu: bool = False,
        use_ollama: bool = True
    ):
        """
        Inicializa adapter com LocalLLM.
        
        Args:
            model_name: Nome do modelo (Ollama format: qwen2.5:3b ou HuggingFace: Qwen/Qwen2.5-3B-Instruct)
            force_cpu: Força uso de CPU (apenas HuggingFace)
            use_ollama: Se True, usa Ollama (GPU). Se False, usa HuggingFace
        """
        self.model_name = model_name
        self.force_cpu = force_cpu
        self.use_ollama = use_ollama
        self._llm = None
        self._model = None
        self._tokenizer = None
        self._device = None
        self._ollama_client = None
        
        if use_ollama:
            logger.info(f"🚀 Inicializando Ollama: {model_name}")
            logger.info("  🎮 Usando GPU via Ollama")
        else:
            logger.info(f"🤖 Inicializando HuggingFace: {model_name}")
            if force_cpu:
                logger.info("  💻 Modo CPU forçado")
    
    @property
    def llm(self):
        """Lazy loading do modelo HuggingFace."""
        if self._llm is None:
            import torch
            from transformers import AutoTokenizer, AutoModelForCausalLM
            
            logger.info(f"📥 Carregando modelo HuggingFace: {self.model_name}")
            
            # Define device
            if self.force_cpu or not torch.cuda.is_available():
                device = "cpu"
                logger.info("  💻 Usando CPU")
            else:
                device = "cuda"
                logger.info("  🚀 Usando GPU")
            
            # Carrega tokenizer e modelo
            self._tokenizer = AutoTokenizer.from_pretrained(
                self.model_name,
                trust_remote_code=True
            )
            
            self._model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                torch_dtype=torch.float32 if device == "cpu" else torch.float16,
                trust_remote_code=True,
                device_map=device
            )
            
            self._device = device
            self._llm = True  # Marca como carregado
            logger.info("✅ Modelo carregado com sucesso")
        
        return self._llm
    
    def generate_content(self, prompt: str, **kwargs) -> 'GeneratedResponse':
        """
        Gera conteúdo usando LLM local (Ollama ou HuggingFace).
        
        Interface compatível com genai.GenerativeModel.generate_content()
        
        Args:
            prompt: Prompt para geração
            **kwargs: Argumentos adicionais (ignorados por compatibilidade)
        
        Returns:
            Objeto compatível com response do Gemini
        """
        if self.use_ollama:
            # Usa Ollama
            if self._ollama_client is None:
                import ollama
                self._ollama_client = ollama
            
            response = self._ollama_client.generate(
                model=self.model_name,
                prompt=prompt
            )
            
            text = response['response']
        else:
            # Usa HuggingFace
            # Garante que modelo está carregado
            _ = self.llm
            
            # Extrai parâmetros de geração se fornecidos
            temperature = kwargs.get('temperature', 0.7)
            max_tokens = kwargs.get('max_output_tokens', 2000)
            
            # Gera usando modelo HuggingFace
            text = self._generate_text(
                prompt=prompt,
                temperature=temperature,
                max_tokens=max_tokens
            )
        
        # Retorna objeto compatível
        return GeneratedResponse(text=text)
    
    def generate(self, prompt: str, system_prompt: str = None, temperature: float = 0.7, max_tokens: int = 2000) -> str:
        """
        Método direto de geração (compatibilidade com LocalLLM).
        
        Args:
            prompt: Prompt principal
            system_prompt: Prompt de sistema (opcional)
            temperature: Temperatura de geração
            max_tokens: Máximo de tokens
        
        Returns:
            Texto gerado
        """
        if self.use_ollama:
            # Usa Ollama
            if self._ollama_client is None:
                import ollama
                self._ollama_client = ollama
            
            # Se tem system prompt, combina
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"
            else:
                full_prompt = prompt
            
            response = self._ollama_client.generate(
                model=self.model_name,
                prompt=full_prompt,
                options={
                    'temperature': temperature,
                    'num_predict': max_tokens
                }
            )
            
            return response['response']
        else:
            # Usa HuggingFace
            # Garante que modelo está carregado
            _ = self.llm
            
            # Se tem system prompt, combina
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"
            else:
                full_prompt = prompt
            
            return self._generate_text(
                prompt=full_prompt,
                temperature=temperature,
                max_tokens=max_tokens
            )
    
    def _generate_text(self, prompt: str, temperature: float = 0.7, max_tokens: int = 2000) -> str:
        """Geração interna usando HuggingFace."""
        import torch
        
        # Prepara input
        inputs = self._tokenizer(prompt, return_tensors="pt").to(self._device)
        
        # Gera
        with torch.no_grad():
            outputs = self._model.generate(
                **inputs,
                max_new_tokens=max_tokens,
                temperature=temperature,
                do_sample=temperature > 0,
                pad_token_id=self._tokenizer.eos_token_id
            )
        
        # Decodifica apenas a parte gerada (remove o prompt)
        generated_ids = outputs[0][inputs['input_ids'].shape[1]:]
        generated_text = self._tokenizer.decode(generated_ids, skip_special_tokens=True)
        
        return generated_text.strip()

    def generate_knowledge(self, text_content: str, prompt_template: str | None = None) -> str:
        """
        Generate knowledge representation from text content.
        This method is used by the OnboardingJob to create structured knowledge.
        
        Args:
            text_content: Raw text content from documents
        
        Returns:
            Structured knowledge representation (format depends on the persister)
        """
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
