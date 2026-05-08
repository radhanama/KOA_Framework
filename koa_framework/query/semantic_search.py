"""
Módulo de Busca Semântica com Inferência Prolog para o KOA Framework.

Este módulo implementa busca semântica GENÉRICA usando inferência Prolog.
Não possui referências específicas a domínios - é completamente reutilizável.
"""

from typing import Dict, List, Any, Optional
from koa_framework.prolog.engine import PrologEngine


class SemanticSearchEngine:
    """
    Engine de busca semântica GENÉRICO usando inferência Prolog.
    
    Este engine usa capacidades de inferência do Prolog para descobrir
    relacionamentos semânticos. É independente de domínio e pode ser usado
    para qualquer tipo de entidade (artigos, produtos, pessoas, etc).
    """
    
    def __init__(self, prolog_engine: PrologEngine):
        """
        Inicializa o engine de busca semântica.
        
        Args:
            prolog_engine: Instância do motor Prolog do KOA Framework
        """
        self.prolog = prolog_engine
        self._ontology_loaded = False
    
    def load_ontology(self, ontology_code: str) -> None:
        """
        Carrega ontologia Prolog com fatos e regras de inferência.
        
        Args:
            ontology_code: Código Prolog contendo fatos e regras semânticas
        """
        try:
            self.prolog.load_from_string(ontology_code)
            self._ontology_loaded = True
            print("✅ Ontologia semântica carregada no motor Prolog")
        except Exception as e:
            print(f"❌ Erro ao carregar ontologia: {e}")
            self._ontology_loaded = False
    
    def query_direct(self, predicate: str, params: Dict[str, Any] = None, max_results: int = 50) -> List[Dict[str, Any]]:
        """
        Executa query DIRETA no Prolog (apenas fatos).
        
        Args:
            predicate: Nome do predicado Prolog a consultar
            params: Parâmetros para a query (opcional)
            max_results: Número máximo de resultados
            
        Returns:
            Lista de resultados da query
            
        Example:
            # Buscar entidades por conceito
            results = engine.query_direct(
                "has_concept(Entity, 'machine_learning')"
            )
        """
        if not self._ontology_loaded:
            return []
        
        try:
            results = self.prolog.query(predicate, max_results=max_results)
            return results
        except Exception as e:
            print(f"⚠️  Erro na query direta '{predicate}': {e}")
            return []
    
    def query_inferred(self, predicate: str, params: Dict[str, Any] = None, max_results: int = 50) -> List[Dict[str, Any]]:
        """
        Executa query com INFERÊNCIA (usa regras Prolog).
        
        Args:
            predicate: Nome do predicado/regra Prolog a consultar
            params: Parâmetros para a query (opcional)
            max_results: Número máximo de resultados
            
        Returns:
            Lista de resultados inferidos
            
        Example:
            # Buscar entidades relacionadas via inferência
            results = engine.query_inferred(
                "find_related_entities('machine_learning', Entity)"
            )
        """
        if not self._ontology_loaded:
            return []
        
        try:
            results = self.prolog.query(predicate, max_results=max_results)
            return results
        except Exception as e:
            print(f"⚠️  Erro na query inferida '{predicate}': {e}")
            return []
    
    def find_related(self, concept: str, relation_predicate: str = "related_concept", max_results: int = 30) -> List[Dict[str, Any]]:
        """
        Encontra entidades/conceitos relacionados via inferência.
        
        Args:
            concept: Conceito de referência
            relation_predicate: Nome do predicado de relação (customizável)
            max_results: Número máximo de resultados
            
        Returns:
            Lista de entidades/conceitos relacionados
            
        Example:
            # Com predicado customizado da aplicação
            related = engine.find_related('AI', 'relacionado_conceito')
        """
        if not self._ontology_loaded:
            return []
        
        try:
            query = f"{relation_predicate}('{concept}', Related)"
            results = self.prolog.query(query, max_results=max_results)
            return results
        except Exception as e:
            print(f"⚠️  Erro ao buscar relacionados a '{concept}': {e}")
            return []
    
    def find_similar(self, entity_id: str, similarity_predicate: str = "similar_entities", max_results: int = 20) -> List[Dict[str, Any]]:
        """
        Encontra entidades similares via inferência.
        
        Args:
            entity_id: ID da entidade de referência
            similarity_predicate: Nome do predicado de similaridade (customizável)
            max_results: Número máximo de resultados
            
        Returns:
            Lista de entidades similares
            
        Example:
            # Com predicado customizado
            similar = engine.find_similar('prod_1', 'artigos_similares_semanticos')
        """
        if not self._ontology_loaded:
            return []
        
        try:
            query = f"{similarity_predicate}('{entity_id}', Similar)"
            results = self.prolog.query(query, max_results=max_results)
            return results
        except Exception as e:
            print(f"⚠️  Erro ao buscar similares a '{entity_id}': {e}")
            return []
    
    def find_bridges(self, concept: str, bridge_predicate: str = "conceptual_bridge", max_results: int = 15) -> List[Dict[str, Any]]:
        """
        Encontra pontes conceituais entre entidades.
        
        Args:
            concept: Conceito que conecta entidades
            bridge_predicate: Nome do predicado de ponte (customizável)
            max_results: Número máximo de resultados
            
        Returns:
            Lista de pares de entidades conectadas pelo conceito
            
        Example:
            bridges = engine.find_bridges('blockchain', 'ponte_entre_dominios')
        """
        if not self._ontology_loaded:
            return []
        
        try:
            query = f"{bridge_predicate}(Entity1, Entity2, '{concept}')"
            results = self.prolog.query(query, max_results=max_results)
            return results
        except Exception as e:
            print(f"⚠️  Erro ao buscar pontes para '{concept}': {e}")
            return []
    
    def get_entity_profile(self, entity_id: str, predicates: Dict[str, str]) -> Dict[str, Any]:
        """
        Obtém perfil completo de uma entidade usando múltiplas queries.
        
        Args:
            entity_id: ID da entidade
            predicates: Dicionário mapeando aspectos -> predicados Prolog
                       Exemplo: {'concepts': 'entity_has_concept', 
                                'relations': 'entity_related_to'}
            
        Returns:
            Dicionário com perfil completo da entidade
            
        Example:
            profile = engine.get_entity_profile(
                'researcher_123',
                {
                    'direct_concepts': 'expertise_semantica',
                    'collaborators': 'colabora_com',
                    'publications': 'entity'
                }
            )
        """
        if not self._ontology_loaded:
            return {}
        
        profile = {'entity_id': entity_id}
        
        for aspect, predicate in predicates.items():
            try:
                # Construir query baseada no predicado fornecido
                query = f"{predicate}('{entity_id}', Value)"
                results = self.prolog.query(query, max_results=100)
                profile[aspect] = results
            except Exception as e:
                print(f"⚠️  Erro ao obter '{aspect}' para '{entity_id}': {e}")
                profile[aspect] = []
        
        return profile
    
    def explain_inference(self, query: str) -> Optional[str]:
        """
        Explica como uma inferência foi realizada (trace Prolog).
        
        Args:
            query: Query Prolog a explicar
            
        Returns:
            Explicação textual ou None
            
        Note:
            Esta é uma versão simplificada. Para trace completo,
            seria necessário integração mais profunda com SWI-Prolog.
        """
        if not self._ontology_loaded:
            return None
        
        try:
            # Executar query e verificar se há resultados
            results = self.prolog.query(query, max_results=1)
            
            if results:
                return f"Query '{query}' satisfeita via inferência Prolog. {len(results)} resultado(s) encontrado(s)."
            else:
                return f"Query '{query}' não pode ser satisfeita na base de conhecimento atual."
                
        except Exception as e:
            return f"Erro ao explicar query: {e}"
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Obtém estatísticas GENÉRICAS da base de conhecimento.
        
        Returns:
            Dicionário com estatísticas (independente de domínio)
        """
        if not self._ontology_loaded:
            return {'ontology_loaded': False}
        
        stats = {
            'ontology_loaded': True,
            'predicates': {}
        }
        
        try:
            # Contar fatos por predicado (método genérico)
            # Nota: Isso requer que a aplicação forneça os nomes dos predicados
            # ou implementar introspecção no Prolog
            
            # Por enquanto, retornar estrutura básica
            stats['info'] = 'Use query_direct() para contar fatos específicos do seu domínio'
            
        except Exception as e:
            stats['error'] = str(e)
        
        return stats
    
    def count_facts(self, predicate_pattern: str) -> int:
        """
        Conta número de fatos que satisfazem um padrão.
        
        Args:
            predicate_pattern: Padrão do predicado (ex: "entity(_, _, _)")
            
        Returns:
            Número de fatos encontrados
            
        Example:
            total_entities = engine.count_facts("entity(ID, _, _)")
        """
        if not self._ontology_loaded:
            return 0
        
        try:
            results = self.prolog.query(predicate_pattern, max_results=100000)
            return len(results)
        except Exception as e:
            print(f"⚠️  Erro ao contar fatos '{predicate_pattern}': {e}")
            return 0
    
    def is_ontology_loaded(self) -> bool:
        """Verifica se a ontologia está carregada."""
        return self._ontology_loaded