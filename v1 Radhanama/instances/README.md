# KOA Framework Instances

This directory contains domain-specific implementations and configurations for the KOA Framework.

## Architecture

The KOA Framework core is **domain-agnostic** and provides generic interfaces for:
- Graph construction and querying
- Semantic enrichment
- Competency question-based enrichment
- LLM integration

**Instances** provide domain-specific implementations by:
1. Extending base classes with domain logic
2. Providing domain-specific configurations
3. Implementing custom queries and enrichment strategies

## Available Instances

### Academic Instance (`academic/`)

Domain: Academic research (articles, researchers, citations)

**Domain-specific concepts:**
- `Producao` (Production/Article)
- `Professor` (Researcher)
- `PRODUZIU` (Produced relationship)
- Abstract-based enrichment

**Files:**
- `enricher.py`: `AcademicCompetencyEnricher` - enriches academic productions

**Usage:**
```python
from KOA_Framework.instances.academic.enricher import AcademicCompetencyEnricher

enricher = AcademicCompetencyEnricher(engine=neo4j_engine)
stats = enricher.enrich_from_nodes(limit=10)
```

### Contracts Instance (`contracts/`)

Domain: Legal contracts and clauses

**Domain-specific concepts:**
- `Contract`
- `Clause`
- `Party`
- Contract risk analysis

## Creating a New Instance

1. Create a new directory under `instances/`
2. Implement domain-specific enrichers extending base classes:
   ```python
   from koa_framework.graph.competency_enricher import BaseCompetencyEnricher
   
   class MyDomainEnricher(BaseCompetencyEnricher):
       def _fetch_nodes(self, limit):
           # Domain-specific Neo4j query
           pass
       
       def _analyze_node(self, node):
           # Domain-specific LLM analysis
           pass
   ```

3. Create a `.env` file with domain-specific configuration:
   ```bash
   KOA_NODE_LABEL=MyNodeType
   KOA_RELATION_TYPE=MY_RELATION
   KOA_DOMAIN_DESCRIPTION=my domain description
   KOA_ENTITY_EXAMPLES=entity1, entity2, entity3
   ```

## Configuration Variables

Domain-specific configurations available through `KOAConfig`:

- `KOA_NODE_LABEL`: Main node type (e.g., `Producao`, `Contract`)
- `KOA_RELATION_TYPE`: Main relationship type (e.g., `MENCIONA`, `REFERENCES`)
- `KOA_DOMAIN_DESCRIPTION`: Domain description for LLM prompts
- `KOA_ENTITY_EXAMPLES`: Example entities for LLM prompts

See `KOA_Framework/koa_framework/config/koa_config.py` for all available configurations.

## Best Practices

1. **Keep core generic**: Never hardcode domain-specific logic in `koa_framework/`
2. **Use configuration**: Prefer environment variables over hardcoded values
3. **Document your instance**: Include README with domain concepts and usage
4. **Test in isolation**: Each instance should be independently testable

## Integration with Projects

Projects (like QuemPUC) should:
1. Import the instance-specific enricher
2. Set environment variables from `.env.{project}` file
3. Use the enricher in their pipelines

Example for QuemPUC:
```bash
# Load domain config
source .env.quempuc

# Run enrichment pipeline
python scripts/run_enrichment_pipeline.py
```
