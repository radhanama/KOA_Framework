from typing import Dict, Any, Optional

from koa_framework.prolog.engine import PrologEngine


class HybridQueryEngine:
    """Engine de consulta híbrida.

    Nesta primeira versão, foca em Prolog, mas já prevê integração futura
    com fontes estruturadas (SQL, etc.).

    Entrada: um dict de intent produzido pelo IntentRefinementLLM.
    Saída: um dict com resultados e metadados.
    """

    def __init__(self, prolog_engine: PrologEngine):
        self.prolog_engine = prolog_engine
        # Futuro: adicionar sql_source e semantic_mapper

    def _build_prolog_query_from_intent(self, intent: Dict[str, Any]) -> Optional[str]:
        """Heurística simples para montar uma query Prolog a partir da intent.

        Esta função é um ponto de extensão (hotspot): em domínios reais,
        será customizada para mapear intents para predicados específicos.
        """
        goal = intent.get("goal", "") or ""
        entities = intent.get("entities", []) or []

        # Exemplo simples: se a intenção envolve "número do contrato",
        # usar o predicado contract_number/1.
        lower_goal = goal.lower()
        if "número do contrato" in lower_goal or "numero do contrato" in lower_goal:
            return "contract_number(Number)"

        # Caso genérico: não sabemos mapear ainda
        return None

    def run(self, intent: Dict[str, Any]) -> Dict[str, Any]:
        """Executa a query híbrida com base na intent.

        Nesta versão: apenas Prolog. Em versões futuras: Prolog + SQL.
        """
        prolog_query = self._build_prolog_query_from_intent(intent)
        results = []
        if prolog_query:
            try:
                results = self.prolog_engine.query(prolog_query)
            except Exception as e:
                return {
                    "intent": intent,
                    "prolog_query": prolog_query,
                    "error": str(e),
                    "results": [],
                }

        return {
            "intent": intent,
            "prolog_query": prolog_query,
            "results": results,
        }


class HybridEngine:
    """
    Simplified hybrid query engine for the pipeline.
    This version is persister-agnostic and can work with any knowledge representation.
    """
    
    def __init__(self):
        self.knowledge_base = {}
        self.semantic_bridge = None
        self.prolog_engine = None
    
    def load_knowledge(self, knowledge: Dict[str, str]) -> None:
        """
        Load knowledge from any persister.
        
        Args:
            knowledge: Dictionary mapping document IDs to knowledge content
        """
        self.knowledge_base = knowledge
        print(f"  Loaded {len(knowledge)} knowledge documents")
        
        # Initialize Prolog engine if knowledge is in Prolog format
        # This is detected by checking if content contains Prolog syntax
        if knowledge and self._is_prolog_format(next(iter(knowledge.values()))):
            self._initialize_prolog_engine()
    
    def _is_prolog_format(self, content: str) -> bool:
        """Check if content appears to be in Prolog format."""
        # Simple heuristic: check for common Prolog patterns
        return ':-' in content or content.strip().endswith('.')
    
    def _initialize_prolog_engine(self) -> None:
        """Initialize Prolog engine with loaded knowledge."""
        try:
            self.prolog_engine = PrologEngine()
            for doc_id, content in self.knowledge_base.items():
                # Load Prolog facts/rules
                self.prolog_engine.load_from_string(content)
            print("  Prolog engine initialized")
        except Exception as e:
            print(f"  Warning: Could not initialize Prolog engine: {e}")
    
    def load_semantic_bridge(self, bridge_file: str) -> None:
        """
        Load semantic bridge ontology.
        
        Args:
            bridge_file: Path to the semantic bridge TTL file
        """
        with open(bridge_file, 'r') as f:
            self.semantic_bridge = f.read()
        print(f"  Loaded semantic bridge from {bridge_file}")
    
    def query(self, question: str) -> Dict[str, Any]:
        """
        Execute a query against the knowledge base.
        
        Args:
            question: Natural language question
        
        Returns:
            Dictionary with query results
        """
        # Lightweight heuristic query engine:
        # map common keywords -> predicate names and extract matching facts from Prolog text.
        q = (question or "").strip()
        q_lower = q.lower()

        keyword_map = {
            "valor": ["valor_total", "valor_estimado"],
            "data de início": ["data_inicio"],
            "data de inicio": ["data_inicio"],
            "data de término": ["data_fim"],
            "data de termino": ["data_fim"],
            "prazo": ["prazo_vigencia"],
            "vigência": ["prazo_vigencia"],
            "vigencia": ["prazo_vigencia"],
            "contratante": ["contratante"],
            "contratada": ["contratada"],
            "cnpj": ["cnpj"],
            "objeto": ["objeto"],
            "pagamento": ["forma_de_pagamento", "modelo_cobranca"],
        }

        predicates: list[str] = []
        for kw, preds in keyword_map.items():
            if kw in q_lower:
                predicates.extend(preds)
        predicates = list(dict.fromkeys(predicates))

        if not predicates:
            return {
                "status": "unknown",
                "engine": "heuristic",
                "question": q,
                "message": "Não consegui mapear sua pergunta para um predicado conhecido.",
            }

        import re

        matches: list[dict[str, Any]] = []
        for doc_id, content in (self.knowledge_base or {}).items():
            if not content:
                continue
            for predicate in predicates:
                # Match both facts ending with '.' and multi-line facts (best-effort)
                pattern = re.compile(rf"\b{re.escape(predicate)}\s*\(([^\)]*)\)\s*\.", re.IGNORECASE)
                for m in pattern.finditer(content):
                    matches.append(
                        {
                            "document": doc_id,
                            "predicate": predicate,
                            "args": m.group(1).strip(),
                            "fact": m.group(0).strip(),
                        }
                    )

        if not matches:
            return {
                "status": "not_found",
                "engine": "heuristic",
                "question": q,
                "predicates": predicates,
                "message": "Encontrei o predicado esperado, mas não achei fatos correspondentes nos modelos.",
            }

        return {
            "status": "ok",
            "engine": "heuristic",
            "question": q,
            "predicates": predicates,
            "matches": matches[:25],
        }
