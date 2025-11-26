"""
Função de descoberta de relacionamentos semânticos usando LLM local.

Drop-in replacement para funções Gemini no SemanticGraphBuilder.
"""

import json
import logging
from typing import List, Dict, Any, Optional
import sys
from pathlib import Path

from ..config import KOAConfig
from ..prompts import PromptManager


logger = logging.getLogger(__name__)


def create_local_llm_discover_function(
    model_name: Optional[str] = None,
    force_cpu: Optional[bool] = None,
    use_ollama: Optional[bool] = None
):
    """
    Cria função de descoberta de relacionamentos usando LLM local.
    
    A função retornada tem a assinatura esperada pelo SemanticGraphBuilder:
        func(conceitos: List[str], area_conhecimento: Optional[str] = None) -> List[Dict]
    
    Args:
        model_name: Nome do modelo (usa config se None)
        force_cpu: Força uso de CPU (usa config se None)
        use_ollama: Usa Ollama (usa config se None)
    
    Returns:
        Função de descoberta compatível com SemanticGraphBuilder
    """
    # Usa config se não especificado
    if model_name is None:
        model_name = KOAConfig.get_model_name()
    if force_cpu is None:
        force_cpu = KOAConfig.get_force_cpu()
    if use_ollama is None:
        use_ollama = KOAConfig.get_use_ollama()
    
    # Lazy import e inicialização do LLM
    _llm_instance = None
    _prompt_manager = PromptManager()
    
    def _get_llm():
        nonlocal _llm_instance
        if _llm_instance is None:
            from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
            
            logger.info(f"🤖 Carregando LLM local para descoberta: {model_name}")
            _llm_instance = LocalLLMAdapter(
                model_name=model_name,
                force_cpu=force_cpu,
                use_ollama=use_ollama
            )
            logger.info("✅ LLM local carregado")
        
        return _llm_instance
    
    def discover_relations(
        conceitos: List[str],
        area_conhecimento: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Descobre relacionamentos semânticos entre conceitos usando LLM local.
        
        Args:
            conceitos: Lista de conceitos (normalizados)
            area_conhecimento: Área de conhecimento (contexto)
        
        Returns:
            Lista de dicionários com:
                - tipo: str (tipo do relacionamento)
                - origem: str (conceito origem)
                - destino: str (conceito destino)
                - explicacao: str (explicação da relação)
                - confianca: float (0-1)
        """
        if not conceitos:
            return []
        
        llm = _get_llm()
        
        # Monta prompt
        conceitos_str = ", ".join([f'"{c}"' for c in conceitos])
        area_contexto = f"\nÁrea de conhecimento: {area_conhecimento}" if area_conhecimento else ""
        
        # Config de parâmetros
        min_relations = KOAConfig.get_semantic_min_relations()
        ideal_relations = KOAConfig.get_semantic_ideal_relations()
        min_confidence = KOAConfig.get_semantic_min_confidence()
        max_confidence = KOAConfig.get_semantic_max_confidence()
        
        # Carrega prompts dos templates
        system_prompt = _prompt_manager.get_prompt('semantic_system')
        
        prompt = _prompt_manager.get_prompt(
            'semantic_discovery',
            conceitos_str=conceitos_str,
            area_contexto=area_contexto,
            min_relations=min_relations,
            ideal_relations=ideal_relations,
            min_confidence=min_confidence,
            max_confidence=max_confidence
        )
        
        try:
            # Gera resposta (com max_tokens da config)
            response = llm.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=KOAConfig.get_temperature(),
                max_tokens=KOAConfig.get_max_tokens()
            )
            
            # Limpa resposta
            response = response.strip()
            
            if response.startswith("```"):
                response = response.split("```")[1]
                if response.startswith("json"):
                    response = response[4:]
                response = response.strip()
            
            # Parse JSON
            data = json.loads(response)
            
            # Suporta vários formatos:
            # 1. {"relationships": [...]}
            # 2. [...]  (lista direta)
            # 3. [{relationships: [...]}, {...}]  (lista de objetos, cada um com relationships)
            if isinstance(data, list):
                # Verifica se é lista de objetos com campo "relationships"
                if data and isinstance(data[0], dict) and 'relationships' in data[0]:
                    # Extrai relationships de cada objeto e concatena
                    relationships = []
                    for obj in data:
                        if 'relationships' in obj:
                            relationships.extend(obj['relationships'])
                else:
                    # Lista direta de relacionamentos
                    relationships = data
            elif isinstance(data, dict):
                relationships = data.get("relationships", [])
            else:
                logger.error(f"❌ Formato inesperado: {type(data)}")
                return []
            
            logger.info(f"✅ Descobertos {len(relationships)} relacionamentos")
            
            return relationships
            
        except json.JSONDecodeError as e:
            logger.error(f"❌ Erro ao parsear JSON: {e}")
            logger.error(f"Resposta (primeiros 500 chars): {response[:500]}...")
            return []
        except Exception as e:
            logger.error(f"❌ Erro ao descobrir relacionamentos: {e}")
            return []
    
    return discover_relations
