"""
Função de descoberta de relacionamentos semânticos usando LLM local.

Drop-in replacement para funções Gemini no SemanticGraphBuilder.
"""

import json
import logging
from typing import List, Dict, Any, Optional
import sys
from pathlib import Path


logger = logging.getLogger(__name__)


def create_local_llm_discover_function(
    model_name: str = "Qwen/Qwen2.5-7B-Instruct",
    force_cpu: bool = True
):
    """
    Cria função de descoberta de relacionamentos usando LLM local.
    
    A função retornada tem a assinatura esperada pelo SemanticGraphBuilder:
        func(conceitos: List[str], area_conhecimento: Optional[str] = None) -> List[Dict]
    
    Args:
        model_name: Nome do modelo HuggingFace
        force_cpu: Força uso de CPU
    
    Returns:
        Função de descoberta compatível com SemanticGraphBuilder
    """
    # Lazy import e inicialização do LLM
    _llm_instance = None
    
    def _get_llm():
        nonlocal _llm_instance
        if _llm_instance is None:
            # Import LocalLLM
            project_root = Path(__file__).parent.parent.parent.parent
            if str(project_root) not in sys.path:
                sys.path.insert(0, str(project_root))
            
            from app.search_engines.koa.llm.local_llm import LocalLLM
            
            logger.info(f"🤖 Carregando LLM local para descoberta: {model_name}")
            _llm_instance = LocalLLM(
                model_name=model_name,
                force_cpu=force_cpu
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
        area_ctx = f"\nÁrea de conhecimento: {area_conhecimento}" if area_conhecimento else ""
        
        system_prompt = """Você é um especialista em análise semântica e ontologias acadêmicas.
Sua tarefa é identificar relacionamentos semânticos entre conceitos de pesquisa."""
        
        prompt = f"""Analise os seguintes conceitos de pesquisa e identifique relacionamentos semânticos entre eles.{area_ctx}

CONCEITOS: {conceitos_str}

Identifique relacionamentos como:
- FUNDAMENTA: conceito A fundamenta teoricamente B
- APLICA: conceito A aplica/usa B na prática
- MELHORA: conceito A melhora/otimiza B
- ESTUDA: conceito A estuda/analisa B
- RESOLVE: conceito A resolve problema B
- DEPENDE: conceito A depende de B
- RELACIONADO_A: relação genérica (use apenas se nenhum outro tipo se aplica)
- Crie outros tipos quando apropriado

FORMATO DE SAÍDA (JSON):
{{
  "relationships": [
    {{
      "tipo": "TIPO_RELACAO",
      "origem": "conceito_origem",
      "destino": "conceito_destino",
      "explicacao": "Breve explicação do relacionamento",
      "confianca": 0.85
    }}
  ]
}}

IMPORTANTE:
- Identifique 3-10 relacionamentos relevantes
- Use confiança >0.7 para relações bem fundamentadas
- Seja específico no tipo de relação
- Retorne APENAS JSON válido, sem texto adicional

JSON:"""
        
        try:
            # Gera resposta
            response = llm.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.3,  # Baixa para consistência
                max_tokens=2000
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
            relationships = data.get("relationships", [])
            
            logger.info(f"✅ Descobertos {len(relationships)} relacionamentos")
            
            return relationships
            
        except json.JSONDecodeError as e:
            logger.error(f"❌ Erro ao parsear JSON: {e}")
            logger.error(f"Resposta: {response[:500]}...")
            return []
        except Exception as e:
            logger.error(f"❌ Erro ao descobrir relacionamentos: {e}")
            return []
    
    return discover_relations
