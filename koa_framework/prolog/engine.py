import re
from typing import List, Dict
import tempfile
import os

try:  # pragma: no cover - optional dependency in CI/test environments
    from pyswip import Prolog as _SWIProlog
except Exception:  # ImportError (no pyswip) or SwiPrologNotFoundError (no native binary)  # pragma: no cover
    _SWIProlog = None


class _MissingProlog:  # pragma: no cover - only used when pyswip missing
    def __init__(self, *args, **kwargs):
        raise ModuleNotFoundError(
            "No module named 'pyswip'. Install pyswip + SWI-Prolog to enable Prolog execution."
        )


# Exported name used throughout the framework (and patched in tests).
Prolog = _SWIProlog or _MissingProlog


class PrologEngine:
    """Carrega código Prolog e executa consultas usando SWI-Prolog via pyswip.

    Inspirado em testes/KOA_Query_Prolog.ipynb (assertz dos predicados).
    """

    def __init__(self):
        self.prolog = Prolog()
        # Desabilitar trace/debug do Prolog para não poluir a saída
        try:
            list(self.prolog.query("notrace"))
            list(self.prolog.query("nodebug"))
        except:
            pass  # Se falhar, continuar mesmo assim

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

    def load_from_string(self, prolog_code: str, use_temp_file: bool = True) -> None:
        """
        Carrega código Prolog na base de conhecimento.
        
        Args:
            prolog_code: Código Prolog com fatos e regras
            use_temp_file: Se True, usa arquivo temporário (MUITO mais rápido para grandes bases)
                          Se False, usa assertz individual (lento mas útil para debug)
        """
        if use_temp_file:
            # MÉTODO RÁPIDO: Salvar em arquivo temporário e consultar
            # Isso é MUITO mais eficiente que assertz individual
            try:
                with tempfile.NamedTemporaryFile(mode='w', suffix='.pl', delete=False) as f:
                    f.write(prolog_code)
                    temp_path = f.name
                
                # Consultar o arquivo (carrega tudo de uma vez)
                list(self.prolog.query(f"consult('{temp_path}')"))
                
                # Remover arquivo temporário
                os.unlink(temp_path)
                
            except Exception as e:
                print(f"❌ Erro ao carregar via arquivo temporário: {e}")
                print("⚠️  Tentando método alternativo (assertz)...")
                self._load_via_assertz(prolog_code)
        else:
            # MÉTODO LENTO: assertz individual (útil para debug)
            self._load_via_assertz(prolog_code)
    
    def _load_via_assertz(self, prolog_code: str) -> None:
        """Método alternativo: assertz individual de cada predicado."""
        predicates = self._extract_predicates(prolog_code)
        total = len(predicates)
        
        print(f"📝 Carregando {total} predicados via assertz...")
        
        for i, pred in enumerate(predicates):
            if i % 100 == 0:
                print(f"  Progresso: {i}/{total} predicados carregados...")
            
            term = pred.rstrip().rstrip(".")
            try:
                list(self.prolog.query(f"assertz(({term}))"))
            except Exception as e:
                # Em linha com os notebooks: logar e continuar
                print(f"⚠️  Falha ao assertar predicado {i}: {e}")

    def query(self, query_str: str, max_results: int | None = None) -> List[Dict[str, object]]:
        """Executa uma consulta Prolog e devolve os resultados como lista de dicts."""
        results = []
        try:
            for i, sol in enumerate(self.prolog.query(query_str)):
                results.append(dict(sol))
                if max_results is not None and i + 1 >= max_results:
                    break
        except Exception as e:
            print(f"⚠️  Erro na query Prolog '{query_str}': {e}")
        
        return results
