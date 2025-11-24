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
    model_name: str = "TinyLlama/TinyLlama-1.1B-Chat-v1.0",
    force_cpu: bool = True
):
    """
    Cria função de descoberta de relacionamentos usando LLM local.
    
    A função retornada tem a assinatura esperada pelo SemanticGraphBuilder:
        func(conceitos: List[str], area_conhecimento: Optional[str] = None) -> List[Dict]
    
    Args:
        model_name: Nome do modelo HuggingFace (padrão: Qwen2.5-3B, balanço qualidade/velocidade)
        force_cpu: Força uso de CPU
    
    Returns:
        Função de descoberta compatível com SemanticGraphBuilder
    """
    # Lazy import e inicialização do LLM
    _llm_instance = None
    
    def _get_llm():
        nonlocal _llm_instance
        if _llm_instance is None:
            # Import LocalLLM - adiciona quempuc ao path
            koa_framework_root = Path(__file__).parent.parent.parent
            quempuc_root = koa_framework_root.parent
            
            if str(quempuc_root) not in sys.path:
                sys.path.insert(0, str(quempuc_root))
            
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
        
        prompt = f"""Você é um especialista em análise semântica de pesquisas acadêmicas. Analise os conceitos abaixo e identifique TODOS os relacionamentos semânticos relevantes entre eles.{area_ctx}

CONCEITOS: {conceitos_str}

TIPOS DE RELACIONAMENTOS (use o mais específico possível):
- FUNDAMENTA: A fornece base teórica para B
- APLICA: A utiliza/implementa B na prática
- MELHORA: A otimiza/aprimora B
- ESTUDA: A investiga/analisa B
- RESOLVE: A soluciona problema B
- DEPENDE: A requer B para funcionar
- RELACIONADO_A: A tem relação genérica com B
- HABILITA: A permite/possibilita B
- COMPLEMENTA: A complementa B
- CAUSA: A causa/gera B
- Use outros tipos quando apropriado (ex: CONTRADIZ, VALIDA, ESTENDE)

INSTRUÇÕES:
1. Identifique TODOS os relacionamentos relevantes (mínimo 5, ideal 10-20)
2. Seja específico e preciso no tipo de relação
3. Use confiança 0.7-0.95 baseada na clareza da relação
4. Priorize relacionamentos diretos e significativos
5. Evite relacionamentos triviais ou óbvios demais

FORMATO (JSON válido, sem texto adicional):
{{
  "relationships": [
    {{
      "tipo": "TIPO_RELACAO",
      "origem": "conceito_origem_exato",
      "destino": "conceito_destino_exato",
      "explicacao": "Explicação clara e concisa (1-2 linhas)",
      "confianca": 0.85
    }}
  ]
}}

JSON:"""
        
        try:
            # Gera resposta (com max_tokens maior para mais relacionamentos)
            response = llm.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.3,  # Baixa para consistência
                max_tokens=4000  # Aumentado para permitir mais relacionamentos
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
