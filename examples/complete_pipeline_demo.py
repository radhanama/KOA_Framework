"""
Complete KOA Framework Pipeline Demo.

This demo consolidates and replaces the old demo_pipeline.py and demo_end_to_end.py
by using the new pipeline architecture.

It demonstrates the complete workflow:
1. Document onboarding (text to knowledge)
2. Ontology bootstrap creation
3. Semantic requirements unpacking
4. Semantic bridge generation
5. Query engine with clarification support
"""

import os
from pathlib import Path

from koa_framework.pipeline import Box, Pipeline
from koa_framework.pipeline.jobs.onboarding_job import OnboardingJob
from koa_framework.pipeline.jobs.bootstrap_guided_onboarding_job import BootstrapGuidedOnboardingJob
from koa_framework.pipeline.jobs.ontology_bootstrap_job import OntologyBootstrapJob
from koa_framework.pipeline.jobs.semantic_unpacking_job import SemanticUnpackingJob
from koa_framework.pipeline.jobs.semantic_bridge_job import SemanticBridgeJob
from koa_framework.pipeline.jobs.semantic_refinement_job import SemanticRefinementJob
from koa_framework.pipeline.jobs.query_engine_job import QueryEngineJob
from koa_framework.persistence.prolog_persister import PrologPersister
from koa_framework.query.clarification_engine import ClarificationEngine, ConversationalQueryEngine


def setup_demo_environment():
    """Create demo directories and sample files if they don't exist."""
    base_dir = Path("./demo_data")
    base_dir.mkdir(exist_ok=True)
    
    # Create directories
    (base_dir / "input_documents").mkdir(exist_ok=True)
    (base_dir / "output").mkdir(exist_ok=True)
    
    # Create sample contract document if it doesn't exist
    sample_doc = base_dir / "input_documents" / "contract_048_2022.txt"
    if not sample_doc.exists():
        sample_doc.write_text("""
Contrato de Prestação de Serviços de TI

Contrato Número: 048/2022-ETL
Partes:
- BNDES (CNPJ: 33.657.248/0001-89)
- TGV Tecnologia Ltda (CNPJ: 12.345.678/0001-90)

Objeto: Prestação de serviços de desenvolvimento e manutenção de sistemas ETL
Valor Total: R$ 1.000.000,00
Prazo: 12 meses
Início: 01/01/2022

Cláusula Primeira - Do Objeto:
O presente contrato tem por objeto a prestação de serviços de desenvolvimento
e manutenção de sistemas de ETL (Extract, Transform, Load).

Cláusula Segunda - Das Obrigações do Contratado:
A contratada é responsável pela manutenção das condições de habilitação durante
toda a vigência do contrato.

Cláusula Terceira - Da Segurança da Informação:
O contratado deverá observar as normas de segurança cibernética estabelecidas
pelo BNDES.
""")
    
    # Create sample competency questions if they don't exist
    questions_file = base_dir / "competency_questions.txt"
    if not questions_file.exists():
        questions_file.write_text("""Domain: Contratos de TI
Language: pt-BR

Qual é o número do contrato?
Quais são as partes do contrato?
Qual é o valor total do contrato?
Qual é o prazo de vigência do contrato?
Quais contratos envolvem terceirização de mão-de-obra?
Quais contratos envolvem riscos de segurança cibernética?
Quais são as obrigações do contratado?
Quando o contrato foi iniciado?
""")
    
    return base_dir


def run_basic_pipeline(base_dir: Path):
    """
    Run basic pipeline without bootstrap guidance.
    
    This is the simplest approach, similar to Notebook 1.
    """
    print("=" * 70)
    print("DEMO 1: Basic Pipeline (Like Notebook 1)")
    print("=" * 70)
    
    # Create persister
    prolog_persister = PrologPersister(output_dir=str(base_dir / "output" / "prolog"))
    
    # Create pipeline
    jobs = [
        OnboardingJob(
            input_dir=str(base_dir / "input_documents"),
            persister=prolog_persister
        ),
        OntologyBootstrapJob(
            output_dir=str(base_dir / "output" / "ontology")
        ),
        SemanticUnpackingJob(
            input_file=str(base_dir / "competency_questions.txt"),
            output_dir=str(base_dir / "output" / "semantic")
        ),
        SemanticBridgeJob(
            output_dir=str(base_dir / "output" / "bridge")
        ),
        QueryEngineJob()
    ]
    
    pipeline = Pipeline(jobs=jobs)
    box = Box()
    final_box = pipeline.run(box)
    
    print("\n✅ Basic Pipeline completed!")
    return final_box


def run_advanced_pipeline_with_refinement(base_dir: Path):
    """
    Run advanced pipeline with semantic refinement.
    
    This adds the two-stage process from Notebook 1:
    base ontology + semantic refinement.
    """
    print("\n" + "=" * 70)
    print("DEMO 2: Pipeline with Semantic Refinement (Like Notebook 1 - Two Stage)")
    print("=" * 70)
    
    # Create semantic rules file
    semantic_rules_file = base_dir / "semantic_rules.pl"
    if not semantic_rules_file.exists():
        semantic_rules_file.write_text("""
% Semantic rules for contract validation

% A contract must have parties
valid_contract(Contract) :- 
    contract(Contract),
    has_party(Contract, _).

% A contract must have a value
valid_contract(Contract) :-
    contract(Contract),
    contract_value(Contract, _).

% Security risk if contract involves cybersecurity
security_risk(Contract) :-
    contract(Contract),
    involves_cybersecurity(Contract).
""")
    
    prolog_persister = PrologPersister(output_dir=str(base_dir / "output" / "prolog_refined"))
    
    jobs = [
        OnboardingJob(
            input_dir=str(base_dir / "input_documents"),
            persister=prolog_persister
        ),
        SemanticRefinementJob(
            semantic_rules_file=str(semantic_rules_file)
        ),
        OntologyBootstrapJob(
            output_dir=str(base_dir / "output" / "ontology_refined")
        ),
        SemanticUnpackingJob(
            input_file=str(base_dir / "competency_questions.txt"),
            output_dir=str(base_dir / "output" / "semantic_refined")
        ),
        SemanticBridgeJob(
            output_dir=str(base_dir / "output" / "bridge_refined")
        ),
        QueryEngineJob()
    ]
    
    pipeline = Pipeline(jobs=jobs)
    box = Box()
    final_box = pipeline.run(box)
    
    print("\n✅ Pipeline with Semantic Refinement completed!")
    return final_box


def run_bootstrap_guided_pipeline(base_dir: Path):
    """
    Run pipeline with bootstrap-guided onboarding.
    
    This implements the approach from Notebook 3:
    - First create bootstrap from one document
    - Then use it to guide onboarding of other documents
    """
    print("\n" + "=" * 70)
    print("DEMO 3: Bootstrap-Guided Pipeline (Like Notebook 3)")
    print("=" * 70)
    
    # First, create bootstrap from first document
    prolog_persister_initial = PrologPersister(
        output_dir=str(base_dir / "output" / "bootstrap_initial")
    )
    
    bootstrap_creation_jobs = [
        OnboardingJob(
            input_dir=str(base_dir / "input_documents"),
            persister=prolog_persister_initial
        ),
        OntologyBootstrapJob(
            output_dir=str(base_dir / "output" / "bootstrap_ontology")
        )
    ]
    
    bootstrap_pipeline = Pipeline(jobs=bootstrap_creation_jobs)
    bootstrap_box = Box()
    bootstrap_box = bootstrap_pipeline.run(bootstrap_box)
    
    print("\n📋 Bootstrap ontology created. Now using it to guide further onboarding...")
    
    # Now use bootstrap to guide onboarding of all documents
    prolog_persister_guided = PrologPersister(
        output_dir=str(base_dir / "output" / "bootstrap_guided")
    )
    
    guided_jobs = [
        BootstrapGuidedOnboardingJob(
            input_dir=str(base_dir / "input_documents"),
            persister=prolog_persister_guided,
            example_ontology_path=prolog_persister_initial.get_file_paths()[0] if prolog_persister_initial.get_file_paths() else None
        ),
        SemanticUnpackingJob(
            input_file=str(base_dir / "competency_questions.txt"),
            output_dir=str(base_dir / "output" / "semantic_bootstrap")
        ),
        SemanticBridgeJob(
            output_dir=str(base_dir / "output" / "bridge_bootstrap")
        ),
        QueryEngineJob()
    ]
    
    guided_pipeline = Pipeline(jobs=guided_jobs)
    final_box = guided_pipeline.run(bootstrap_box)
    
    print("\n✅ Bootstrap-Guided Pipeline completed!")
    return final_box


def demo_clarification_engine(final_box: Box, base_dir: Path):
    """
    Demonstrate the clarification engine from Notebook 6.
    
    This is the most important missing feature that handles ambiguous queries.
    """
    print("\n" + "=" * 70)
    print("DEMO 4: Query with Clarification (Like Notebook 6)")
    print("=" * 70)
    
    if 'query_engine' not in final_box.artifacts:
        print("⚠️  Query engine not available. Skipping clarification demo.")
        return
    
    # Create clarification engine
    clarification_engine = ClarificationEngine(
        semantic_requirements_file=str(base_dir / "output" / "semantic" / "koa_semantic_requirements.yml")
        if (base_dir / "output" / "semantic" / "koa_semantic_requirements.yml").exists()
        else None
    )
    
    # Create conversational query engine
    conversational_engine = ConversationalQueryEngine(
        hybrid_engine=final_box.artifacts['query_engine'],
        clarification_engine=clarification_engine
    )
    
    # Test queries
    test_queries = [
        "Qual é o valor do contrato?",  # Clear query
        "Qual é o prazo?",  # Ambiguous - prazo de quê?
        "Quem são as partes?",  # Ambiguous - de qual contrato?
    ]
    
    for query in test_queries:
        print(f"\n🔍 Query: {query}")
        result = conversational_engine.query(query)
        
        if result['status'] == 'needs_clarification':
            print("   ❓ Needs clarification. Questions:")
            for i, q in enumerate(result['clarification_questions'], 1):
                print(f"      {i}. {q}")
        else:
            print(f"   ✅ Answer: {result['result']}")


def main():
    """Run all pipeline demos."""
    # Setup demo environment
    base_dir = setup_demo_environment()
    print(f"📁 Demo environment created at: {base_dir}\n")
    
    # Run different pipeline configurations
    box1 = run_basic_pipeline(base_dir)
    box2 = run_advanced_pipeline_with_refinement(base_dir)
    box3 = run_bootstrap_guided_pipeline(base_dir)
    
    # Demo clarification engine
    demo_clarification_engine(box3, base_dir)
    
    print("\n" + "=" * 70)
    print("🎉 All demos completed successfully!")
    print("=" * 70)
    print(f"\nResults saved to: {base_dir / 'output'}")
    print("\nYou can now:")
    print("  1. Inspect the generated ontologies")
    print("  2. Use the query engines from the final boxes")
    print("  3. Extend the pipeline with custom jobs")


if __name__ == "__main__":
    main()
