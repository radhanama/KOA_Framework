# Diagrama de Classes – koa_framework

```mermaid
classDiagram
    direction LR

    class PdfToTextExtractor {
      +input_dir: str
      +output_dir: str
      +files_config: Dict
      +extract_all() List[str]
      <<frozenspot>>
    }

    class OntologyGenerationAgent {
      +model_name: str
      +api_key_env: str
      +generate_from_text(text) str
      +generate_from_file(path) str
      <<frozenspot>>
    }

    class SemanticRefinementAgent {
      +model_name: str
      +api_key_env: str
      +refine(base_ontology, requirements) str
      <<hotspot>>
    }

    class CompetencyQuestionsLoader {
      +path: str
      +load() List[str]
      <<frozenspot>>
    }

    class CompetencyBasedEnricher {
      +model_name: str
      +api_key_env: str
      +enrich(base_ontology, questions) str
      <<hotspot>>
    }

    class PrologRepository {
      +base_dir: Path
      +save(doc_id, ontology) str
      +load(doc_id) str
      <<frozenspot>>
    }

    class PrologEngine {
      +load_from_string(code) void
      +query(query_str, max_results) List[Dict]
      <<hotspot>>
    }

    class LLMPrologQueryAssistant {
      +model_name: str
      +api_key_env: str
      +answer_question(model, question) str
      +suggest_prolog_query(model, question) str
      <<hotspot>>
    }

    class IntentRefinementLLM {
      +model_name: str
      +api_key_env: str
      +refine(user_question) Dict
      <<hotspot>>
    }

    class HybridQueryEngine {
      -prolog_engine: PrologEngine
      +run(intent) Dict
      <<hotspot>>
    }

    PdfToTextExtractor ..> OntologyGenerationAgent : produz .txt para
    OntologyGenerationAgent --> PrologRepository : salva ontologia
    OntologyGenerationAgent ..> CompetencyBasedEnricher : ontologia base
    CompetencyQuestionsLoader ..> CompetencyBasedEnricher : perguntas
    CompetencyBasedEnricher --> PrologEngine : ontologia enriquecida
    PrologEngine <-- HybridQueryEngine : usa
    IntentRefinementLLM --> HybridQueryEngine : intent
    PrologEngine ..> LLMPrologQueryAssistant : modelo Prolog
```

- **Hotspots** (<<hotspot>>): pontos pensados para serem estendidos/customizados conforme o domínio:
  - `SemanticRefinementAgent`: prompts e estratégias de refino podem mudar por domínio.
  - `CompetencyBasedEnricher`: prompts/estratégias de enriquecimento por perguntas.
  - `PrologEngine`: mapeamento de códigos e estratégias de consulta.
  - `LLMPrologQueryAssistant`: estilo de Q&A e geração de queries.
  - `IntentRefinementLLM`: forma de estruturar intents e unpacking de perguntas.
  - `HybridQueryEngine`: heurísticas que traduzem intents em predicados/queries.

- **Frozenspots** (<<frozenspot>>): componentes mais estáveis, com menos variação esperada:
  - `PdfToTextExtractor`: comportamento de ETL de PDF para texto.
  - `OntologyGenerationAgent`: contrato de gerar Prolog a partir de texto (prompt pode evoluir, mas interface tende a ser estável).
  - `CompetencyQuestionsLoader`: leitura de arquivo texto.
  - `PrologRepository`: persistência simples de `.pl`.

> A ideia é que novos domínios plugam customizações principalmente nos hotspots
> (prompts, heurísticas de mapping, engines adicionais), mantendo os frozenspots
> como infraestrutura reutilizável.
