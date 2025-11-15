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
