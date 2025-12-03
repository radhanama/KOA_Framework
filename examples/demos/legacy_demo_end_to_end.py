"""Demonstração de fluxo ponta a ponta do framework KOA.

Fluxo:
1. Texto -> Prolog (ontologia base)
2. Ontologia base + perguntas de competência -> Ontologia enriquecida
3. Pergunta do usuário -> IntentRefinementLLM -> intent
4. intent -> HybridQueryEngine (PrologEngine) -> resultados
"""

import os
from pathlib import Path

from koa_framework.onboarding.ontology_generation import OntologyGenerationAgent
from koa_framework.competency.questions import CompetencyQuestionsLoader
from koa_framework.competency.enricher import CompetencyBasedEnricher
from koa_framework.prolog.engine import PrologEngine
from koa_framework.query.intent_refinement import IntentRefinementLLM
from koa_framework.query.hybrid_engine import HybridQueryEngine


def main():
    # 1) Texto -> Prolog
    os.environ.setdefault("GOOGLE_API_KEY", "SUA_CHAVE_AQUI")
    onboarding_agent = OntologyGenerationAgent()

    # Texto de exemplo; em produção, viria de contratos reais
    text = """\
    Contrato de prestação de serviços de TI entre BNDES e TGV Tecnologia.
    O contrato número 048/2022 ETL tem duração de 12 meses e valor de R$ 1.000.000.
    A contratada é responsável pela manutenção das condições de habilitação.
    """

    print("[e2e] Gerando ontologia Prolog a partir de texto...")
    prolog_base = onboarding_agent.generate_from_text(text)

    # 2) Enriquecer com perguntas de competência (se existir arquivo; senão, usar dummy)
    competency_path = Path("./KOA_competency_questions.txt")
    if competency_path.exists():
        loader = CompetencyQuestionsLoader(str(competency_path))
        questions = loader.load()
    else:
        questions = [
            "Quais contratos envolvem terceirização de mão-de-obra?",
            "Quais contratos envolvem riscos de segurança cibernética?",
        ]

    enricher = CompetencyBasedEnricher()
    print("[e2e] Enriquecendo ontologia com perguntas de competência...")
    prolog_enriched = enricher.enrich(prolog_base, questions)

    # 3) Carregar ontologia no PrologEngine
    engine = PrologEngine()
    engine.load_from_string(prolog_enriched)

    # 4) Pergunta do usuário -> intent
    user_question = "Qual é o número do contrato do serviço de ETL?"
    intent_llm = IntentRefinementLLM()
    print("[e2e] Fazendo unpacking da pergunta do usuário...")
    intent = intent_llm.refine(user_question)
    print("[e2e] Intent estruturada:")
    print(intent)

    # 5) Executar HybridQueryEngine
    hqe = HybridQueryEngine(engine)
    result = hqe.run(intent)
    print("[e2e] Resultado da consulta Prolog a partir da intent:")
    print(result)


if __name__ == "__main__":
    main()
