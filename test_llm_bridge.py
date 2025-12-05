"""Teste rápido da ponte semântica com LLM"""
import os
from koa_framework.pipeline.jobs.semantic_bridge_job import SemanticBridgeJob
from koa_framework.pipeline.box import Box

# Setup
box = Box()
box.semantic_requirements_file = "./data/modelos/koa_semantic_requirements.yml"
box.ontology_bootstrap_file = "./data/modelos/koa_ontology_bootstrap.ttl"
box.knowledge_documents = [
    "./data/048_2022_ETL.pl",
    "./data/225_2024_AWS.pl"
]

# Test with LLM
print("🤖 Testando geração com LLM...")
job_llm = SemanticBridgeJob(
    output_file="./data/modelos/bridge_llm_test.ttl",
    use_local_llm=True
)

result = job_llm.execute(box)
print(f"✅ Arquivo gerado: {result.semantic_bridge_file}")

# Show first lines
with open(result.semantic_bridge_file, 'r') as f:
    content = f.read()
    print(f"\n📄 Primeiras 1000 caracteres:")
    print(content[:1000])
    print(f"\n📊 Tamanho total: {len(content)} caracteres")
