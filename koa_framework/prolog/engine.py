import re
from typing import List, Dict

from pyswip import Prolog


class PrologEngine:
    """Carrega código Prolog e executa consultas usando SWI-Prolog via pyswip.

    Inspirado em testes/KOA_Query_Prolog.ipynb (assertz dos predicados).
    """

    def __init__(self):
        self.prolog = Prolog()

    @staticmethod
    def _extract_predicates(prolog_code: str) -> List[str]:
        """Extrai predicados Prolog (fatos/regras) de um bloco de código.

        Usa regex semelhante ao usado em testes/KOA_Query_Prolog.ipynb.
        """
        predicates = re.findall(
            r"^[a-z_][a-zA-Z0-9_]*\s*\((?:.|\n)*?\)\s*\.",
            prolog_code,
            re.MULTILINE | re.DOTALL,
        )
        return predicates

    def load_from_string(self, prolog_code: str) -> None:
        """Faz assertz de todos os predicados do código Prolog."""
        predicates = self._extract_predicates(prolog_code)
        for pred in predicates:
            term = pred.rstrip().rstrip(".")
            try:
                self.prolog.assertz(term)
            except Exception as e:
                # Em linha com os notebooks: logar e continuar
                print(f"Falha ao assertar o predicado: {pred}\nErro: {e}")

    def query(self, query_str: str, max_results: int | None = None) -> List[Dict[str, object]]:
        """Executa uma consulta Prolog e devolve os resultados como lista de dicts."""
        results = []
        for i, sol in enumerate(self.prolog.query(query_str)):
            results.append(dict(sol))
            if max_results is not None and i + 1 >= max_results:
                break
        return results
