"""Demonstração mínima do fluxo KOA usando o pacote koa_framework.

Este script não é para produção, mas para testar se as classes principais integram
sem erros de importação e execução básica.
"""

import os
from pathlib import Path

from koa_framework.ingestion.pdf_extractor import PdfToTextExtractor
from koa_framework.onboarding.ontology_generation import OntologyGenerationAgent
from koa_framework.competency.questions import CompetencyQuestionsLoader
from koa_framework.competency.enricher import CompetencyBasedEnricher
from koa_framework.prolog.repository import PrologRepository
from koa_framework.prolog.engine import PrologEngine
from koa_framework.prolog.llm_assistant import LLMPrologQueryAssistant


def main():
    # Esses caminhos devem ser ajustados para o seu ambiente real.
    pdf_dir = "./contratos_pdfs"
    txt_dir = "./contratos_txt"
    ontology_dir = "./ontologias_prolog"
    competency_path = "./KOA_competency_questions.txt"

    # Exemplo de configuração de arquivos PDF
    files_config = {
        # "048_2022 ETL.pdf": (5, None, 60),
    }

    # 1) PDF -> TXT (se houver PDFs configurados)
    extractor = PdfToTextExtractor(pdf_dir, txt_dir, files_config)
    txt_files = extractor.extract_all() if files_config else []

    # 2) TXT -> Prolog (se houver texto)
    os.environ.setdefault("GOOGLE_API_KEY", "SUA_CHAVE_AQUI")
    onboarding_agent = OntologyGenerationAgent()

    if txt_files:
        source_txt = txt_files[0]
        print(f"[demo] Gerando Prolog a partir de {source_txt}...")
        prolog_code = onboarding_agent.generate_from_file(source_txt)
    else:
        # fallback: texto fictício
        dummy_text = "Contrato de prestação de serviços de TI entre BNDES e TGV Tecnologia..."
        print("[demo] Usando texto fictício para gerar Prolog...")
        prolog_code = onboarding_agent.generate_from_text(dummy_text)

    # 3) Salvar ontologia
    repo = PrologRepository(ontology_dir)
    pl_path = repo.save("demo_contrato", prolog_code)
    print(f"[demo] Ontologia salva em {pl_path}")

    # 4) Enriquecer com perguntas de competência (se arquivo existir)
    if Path(competency_path).exists():
        loader = CompetencyQuestionsLoader(competency_path)
        questions = loader.load()
        enricher = CompetencyBasedEnricher()
        prolog_enriched = enricher.enrich(prolog_code, questions)
        print("[demo] Ontologia enriquecida com perguntas de competência.")
    else:
        prolog_enriched = prolog_code
        print("[demo] Arquivo de perguntas de competência não encontrado; seguindo com ontologia base.")

    # 5) Executar Prolog (apenas smoke test)
    engine = PrologEngine()
    engine.load_from_string(prolog_enriched)

    # Tentativa de consulta genérica; pode não existir no modelo, então catch de erro
    try:
        result = engine.query("contract_number(Number)", max_results=1)
        print(f"[demo] Resultado contract_number/1: {result}")
    except Exception as e:
        print(f"[demo] Falha ao consultar contract_number/1: {e}")

    # 6) Perguntar via LLM
    assistant = LLMPrologQueryAssistant()
    answer = assistant.answer_question(prolog_enriched, "Qual é o número do contrato?")
    print("[demo] Resposta LLM sobre o modelo Prolog:")
    print(answer)


if __name__ == "__main__":
    main()
