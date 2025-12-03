"""
Example of using the KOA Framework Pipeline.

This script demonstrates how to use the pipeline to process documents
through all stages: onboarding, ontology bootstrap, semantic unpacking,
semantic bridge creation, and query engine initialization.
"""

from koa_framework.pipeline import Box, Pipeline
from koa_framework.pipeline.jobs.onboarding_job import OnboardingJob
from koa_framework.pipeline.jobs.ontology_bootstrap_job import OntologyBootstrapJob
from koa_framework.pipeline.jobs.semantic_unpacking_job import SemanticUnpackingJob
from koa_framework.pipeline.jobs.semantic_bridge_job import SemanticBridgeJob
from koa_framework.pipeline.jobs.query_engine_job import QueryEngineJob
from koa_framework.persistence.prolog_persister import PrologPersister
from koa_framework.persistence.neo4j_persister import Neo4jPersister


def run_pipeline_with_prolog():
    """
    Run the complete KOA pipeline using Prolog as the persistence layer.
    """
    print("=" * 60)
    print("KOA Framework Pipeline - Prolog Persister")
    print("=" * 60)
    
    # Configuration
    input_documents_dir = "./data/input_documents"
    output_dir = "./data/output"
    competency_questions_file = "./data/competency_questions.txt"
    
    # Create a Prolog persister
    prolog_persister = PrologPersister(output_dir=f"{output_dir}/prolog")
    
    # Initialize the Box (data container)
    box = Box()
    
    # Create pipeline jobs
    jobs = [
        # Step 1: Onboarding - Extract knowledge from documents
        OnboardingJob(
            input_dir=input_documents_dir,
            persister=prolog_persister
        ),
        
        # Step 2: Ontology Bootstrap - Create domain ontology schema
        OntologyBootstrapJob(
            output_dir=f"{output_dir}/ontology"
        ),
        
        # Step 3: Semantic Unpacking - Convert competency questions to YAML
        SemanticUnpackingJob(
            input_file=competency_questions_file,
            output_dir=f"{output_dir}/semantic"
        ),
        
        # Step 4: Semantic Bridge - Create mapping between questions and ontology
        SemanticBridgeJob(
            output_dir=f"{output_dir}/bridge"
        ),
        
        # Step 5: Query Engine - Initialize the hybrid query engine
        QueryEngineJob()
    ]
    
    # Create and run the pipeline
    pipeline = Pipeline(jobs=jobs)
    final_box = pipeline.run(box)
    
    # Access the query engine from the final box
    if 'query_engine' in final_box.artifacts:
        query_engine = final_box.artifacts['query_engine']
        print("\n" + "=" * 60)
        print("Pipeline completed successfully!")
        print("Query engine is ready for use.")
        print("=" * 60)
        
        # Example query
        result = query_engine.query("What are the contract parties?")
        print(f"\nExample query result: {result}")
    else:
        print("\nWarning: Query engine was not initialized.")
    
    return final_box


def run_pipeline_with_neo4j():
    """
    Run the complete KOA pipeline using Neo4j as the persistence layer.
    
    Note: This is a placeholder. The Neo4jPersister needs to be fully implemented.
    """
    print("=" * 60)
    print("KOA Framework Pipeline - Neo4j Persister")
    print("=" * 60)
    
    # Configuration
    input_documents_dir = "./data/input_documents"
    output_dir = "./data/output"
    competency_questions_file = "./data/competency_questions.txt"
    
    # Create a Neo4j persister
    neo4j_persister = Neo4jPersister(
        uri="bolt://localhost:7687",
        user="neo4j",
        password="password"
    )
    
    # Initialize the Box (data container)
    box = Box()
    
    # Create pipeline jobs (same as Prolog, but with different persister)
    jobs = [
        OnboardingJob(
            input_dir=input_documents_dir,
            persister=neo4j_persister
        ),
        OntologyBootstrapJob(
            output_dir=f"{output_dir}/ontology"
        ),
        SemanticUnpackingJob(
            input_file=competency_questions_file,
            output_dir=f"{output_dir}/semantic"
        ),
        SemanticBridgeJob(
            output_dir=f"{output_dir}/bridge"
        ),
        QueryEngineJob()
    ]
    
    # Create and run the pipeline
    pipeline = Pipeline(jobs=jobs)
    final_box = pipeline.run(box)
    
    print("\n" + "=" * 60)
    print("Neo4j pipeline setup complete!")
    print("Note: Neo4jPersister implementation is pending.")
    print("=" * 60)
    
    return final_box


if __name__ == "__main__":
    # Run with Prolog persister
    print("\n### Running with Prolog Persister ###\n")
    box_prolog = run_pipeline_with_prolog()
    
    # Uncomment to run with Neo4j persister (when implemented)
    # print("\n### Running with Neo4j Persister ###\n")
    # box_neo4j = run_pipeline_with_neo4j()
