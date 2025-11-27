# UnifiedEnricher

from koa_framework.config.koa_config import KOAConfig
from koa_framework.prompts.prompt_manager import PromptManager


class UnifiedEnricher:
    """
    Enriquecimento unificado para Neo4j e Prolog usando perguntas de competência e templates.
    """
    def __init__(self, config: KOAConfig = None, prompt_manager: PromptManager = None):
        self.config = config or KOAConfig()
        self.prompt_manager = prompt_manager or PromptManager()
        self.model_name = self.config.get_model_name()
        self.use_ollama = self.config.get_use_ollama()
        self.force_cpu = self.config.get_force_cpu()
        # Lazy import do runner
        self.llm_runner = None

    def _get_llm_runner(self):
        if self.llm_runner is None:
            from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
            self.llm_runner = LocalLLMAdapter(
                model_name=self.model_name,
                force_cpu=self.force_cpu,
                use_ollama=self.use_ollama
            )
        return self.llm_runner

    def enrich(self, input_data, mode="neo4j"):
        """
        Enriquecimento genérico para Neo4j ou Prolog.
        """
        if mode == "neo4j":
            template_name = "competency_analysis"
        elif mode == "prolog":
            template_name = "semantic_discovery"
        else:
            raise ValueError(f"Modo desconhecido: {mode}")

        prompt = self.prompt_manager.get_prompt(template_name, **input_data)
        runner = self._get_llm_runner()
        response = runner.run(prompt)
        return response

    def enrich_neo4j(self, input_data):
        """
        Enriquecimento específico para Neo4j.
        """
        return self.enrich(input_data, mode="neo4j")

    def enrich_prolog(self, input_data):
        """
        Enriquecimento específico para Prolog.
        """
        return self.enrich(input_data, mode="prolog")

    def create_discover_function(self):
        """Retorna uma função compatível com SemanticGraphBuilder.discover_relations.

        Função: func(conceitos_batch: List[str], area_conhecimento: Optional[str]=None) -> List[Dict]
        """
        runner = self._get_llm_runner()
        pm = self.prompt_manager

        def discover(conceitos_batch, area_conhecimento=None):
            conceitos_str = ', '.join(conceitos_batch[:100])
            area_contexto = f"\nÁrea de conhecimento: {area_conhecimento}" if area_conhecimento else ""
            prompt = pm.get_prompt(
                'semantic_discovery',
                conceitos_str=conceitos_str,
                area_contexto=area_contexto,
                min_relations=1,
                ideal_relations=10,
                min_confidence=0.0,
                max_confidence=1.0
            )

            try:
                text = runner.run(prompt)
                # Espera JSON; tentar extrair primeiro json do texto
                import json, re
                m = re.search(r"\{[\s\S]*\}\s*$", text.strip())
                if m:
                    payload = json.loads(m.group(0))
                else:
                    # Fallback: tentar carregar tudo
                    payload = json.loads(text)

                relations = []
                for r in payload.get('relationships', []):
                    relations.append({
                        'tipo': r.get('tipo'),
                        'origem': r.get('origem'),
                        'destino': r.get('destino'),
                        'explicacao': r.get('explicacao', ''),
                        'confianca': float(r.get('confianca', 0.7))
                    })
                return relations

            except Exception:
                return []

        return discover

    def run_competency_enrichment(self, engine, questions_path: str = None):
        """Wrapper que executa o CompetencyGraphEnricher usando as configs do UnifiedEnricher.

        Retorna estatísticas produzidas pelo enricher.
        """
        from .competency_enricher import CompetencyGraphEnricher

        enricher = CompetencyGraphEnricher(
            engine=engine,
            questions_path=questions_path
        )

        # O CompetencyGraphEnricher usa internamente KOAConfig e PromptManager,
        # mas aqui asseguramos que o LLM runner compartilhado possa ser usado
        # quando necessário (mantemos compatibilidade backwards).
        stats = enricher.enrich_from_productions()
        return stats, enricher

    def run_prolog_generation(self, driver, batch_size: int = 50, output_path: str = None):
        """Gera ontologia Prolog com descoberta semântica via LLM.

        Usa o mesmo fluxo unificado: extrai artigos do Neo4j, monta payloads e chama
        o serviço de geração Prolog do app (quando disponível).
        """
        from pathlib import Path

        # Buscar produções
        query = """
        MATCH (prod:Producao)
        OPTIONAL MATCH (prof:Professor)-[:PRODUZIU]->(prod)
        WITH prod, COLLECT({ nome: prof.nome, lattes: prof.lattes, email: prof.email }) as professores
        RETURN prod.ontologyId as ontology_id, prod.doi as doi, prod.titulo as titulo,
               prod.tipo as tipo, prod.ano as ano, prod.abstract as abstract, professores
        ORDER BY prod.ano DESC
        """

        with driver.session() as session:
            result = session.run(query)
            productions = [dict(r) for r in result]

        articles = []
        for prod in productions:
            autores = [p.get('nome') for p in prod.get('professores', []) if p.get('nome')]
            article = {
                'id': prod.get('ontology_id'),
                'ontology_id': prod.get('ontology_id'),
                'titulo': prod.get('titulo'),
                'ano': prod.get('ano'),
                'tipo': prod.get('tipo'),
                'doi': prod.get('doi'),
                'abstract': prod.get('abstract'),
                'autores': autores,
                'professores': prod.get('professores', [])
            }
            articles.append(article)

        try:
            from app.search_engines.koa.services.article_prolog_service import ArticlePrologService
            service = ArticlePrologService(model_name=self.model_name)
            ontology_prolog = service.generate_semantic_ontology(articles)

            out = Path(output_path) if output_path else Path('prolog_kb/semantic_complete.pl')
            out.parent.mkdir(parents=True, exist_ok=True)
            with open(out, 'w', encoding='utf-8') as f:
                f.write(ontology_prolog)

            return len(articles)
        except Exception:
            return 0

    def run_neo4j_semantic_graph(self, driver, gemini_api_key=None, batch_size: int = 30, limit: int = None):
        """Constrói grafo semântico no Neo4j usando SemanticGraphBuilder com a função de discovery unificada."""
        from .neo4j_engine import Neo4jEngine
        from .semantic_graph_builder import SemanticGraphBuilder

        # Buscar produções com abstracts
        query = """
        MATCH (prod:Producao)
        WHERE prod.abstract IS NOT NULL AND prod.abstract <> '' AND prod.abstract <> 'N/A' AND size(prod.abstract) > 100
        OPTIONAL MATCH (prof:Professor)-[:PRODUZIU]->(prod)
        WITH prod, COLLECT({ nome: prof.nome, lattes: prof.lattes }) as professores
        RETURN prod.ontologyId as ontology_id, prod.titulo as titulo, prod.abstract as abstract,
               prod.tipo as tipo, prod.ano as ano, prod.area as area, professores
        ORDER BY prod.ano DESC
        """ + (f"LIMIT {limit}" if limit else "")

        with driver.session() as session:
            result = session.run(query)
            productions = [dict(r) for r in result]

        if not productions:
            return 0

        engine = Neo4jEngine(driver=driver)
        llm_discover_relations = self.create_discover_function()

        builder = SemanticGraphBuilder(engine=engine, llm_discover_func=llm_discover_relations, batch_size=batch_size)

        all_concepts = set()
        documents_added = 0

        for prod in productions:
            titulo = prod.get('titulo', '')
            abstract = prod.get('abstract', '')
            if not abstract or abstract == 'N/A' or len(abstract) < 100:
                continue

            concepts = []
            if titulo:
                titulo_words = [w.strip().lower() for w in titulo.split() if len(w.strip()) > 4 and w.isalpha()]
                concepts.extend(titulo_words[:8])

            if abstract:
                abstract_words = [w.strip().lower() for w in abstract.split() if len(w.strip()) > 5 and w.isalpha()]
                concepts.extend(abstract_words[:15])

            seen = set()
            concepts = [x for x in concepts if not (x in seen or seen.add(x))]

            if not concepts:
                continue

            for concept in concepts:
                builder.add_concept(concept)
                all_concepts.add(concept)

            builder.add_document(doc_id=prod['ontology_id'], titulo=titulo, conceitos=concepts, abstract=abstract, ano=prod.get('ano'), tipo=prod.get('tipo'))
            documents_added += 1

        if all_concepts:
            builder.discover_relations(conceitos=list(all_concepts), area_conhecimento=None)

        try:
            stats = builder.get_statistics()
        except Exception:
            stats = {}

        return documents_added
