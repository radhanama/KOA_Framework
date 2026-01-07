from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.prompts.prompt_templates import (
    SEMANTIC_BRIDGE_SYSTEM,
    SEMANTIC_BRIDGE_PROMPT,
    build_sample_knowledge_block
)
import os

class SemanticBridgeJob(Job):
    """
    Job for creating the semantic bridge ontology (Stage 5).
    
    The semantic bridge maps competency questions to ontology concepts,
    enabling intelligent query answering.
    
    Two generation modes:
    
    1. **LLM mode** (use_local_llm=True, like Notebook 5):
       - Uses LLM to generate rich OWL/Turtle semantic bridge
       - Creates sophisticated mappings between questions and ontology
       - More accurate but slower
       - Recommended for production use
    
    2. **Simple mode** (use_local_llm=False, default for quick tests):
       - Uses keyword-based mapping
       - Fast, no LLM calls needed
       - Good for testing and development
    
    The semantic bridge is NOT the CompetencyEnricher class. That class
    requires Neo4j and is for graph-based enrichment. This job follows
    the notebook 5 approach of using LLM to generate OWL/Turtle directly.
    
    Expects in Box:
        - semantic_requirements_file: Path to YAML file
        - ontology_bootstrap_file: Path to bootstrap ontology
        - output_dir: Directory to save bridge
        - use_local_llm: Boolean flag for generation mode
    """
    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """
        Validates if the semantic requirements and bootstrap ontology are in the box.
        """
        return bool(box.semantic_requirements_file and box.ontology_bootstrap_file)

    def execute(self, box: Box) -> Box:
        """
        Executes the semantic bridge creation.
        
        Two modes:
        1. LLM mode (use_local_llm=True): Uses LLM to generate rich semantic bridge (like notebook 5)
        2. Simple mode: Keyword-based mapping (fast, no LLM needed)
        """
        print("Executing Semantic Bridge Job...")
        
        output_dir = box.output_dir
        output_file = os.path.join(output_dir, "KOA_semantic_bridge.ttl")
        use_local_llm = getattr(box, 'use_local_llm', False)
        
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # Choose generation method
        # Notebook 5 uses an LLM (Gemini) to generate the bridge.
        # Here we default to LLM generation, selecting local vs Gemini based on use_local_llm.
        bridge_mode = getattr(box, 'semantic_bridge_mode', None)  # optional: "llm" | "simple"

        if bridge_mode == "simple":
            bridge_content = self._generate_simple_bridge(
                box.semantic_requirements_file,
                box.ontology_bootstrap_file
            )
        else:
            try:
                bridge_content = self._generate_bridge_with_llm(
                    requirements_file=box.semantic_requirements_file,
                    ontology_file=box.ontology_bootstrap_file,
                    knowledge_docs=(getattr(box, 'knowledge_documents', None) or []),
                    use_local_llm=use_local_llm,
                    gemini_model=getattr(box, 'gemini_model', None),
                    api_key_env=getattr(box, 'gemini_api_key_env', None),
                )
            except Exception as e:
                # Fallback for environments without API key / model
                print(f"  ⚠️  LLM bridge generation failed ({e}); falling back to simple bridge.")
                bridge_content = self._generate_simple_bridge(
                    box.semantic_requirements_file,
                    box.ontology_bootstrap_file
                )
        
        # Save to file
        with open(output_file, 'w') as f:
            f.write(bridge_content)
        
        box.semantic_bridge_file = output_file
        print(f"  Generated semantic bridge file: {output_file}")
        print("Semantic Bridge Job finished.")
        return box
    
    def _generate_simple_bridge(self, requirements_file: str, ontology_file: str) -> str:
        """
        Generate a semantic bridge mapping questions to ontology.
        This is a simplified version that doesn't require Neo4j.
        """
        import yaml
        import re
        
        # Read requirements
        with open(requirements_file, 'r') as f:
            requirements = yaml.safe_load(f)
        
        # Read ontology to extract concepts
        with open(ontology_file, 'r') as f:
            ontology_content = f.read()
        
        # Extract classes from ontology
        classes = self._extract_classes_from_ttl(ontology_content)
        
        # Generate TTL bridge
        bridge_lines = [
            "@prefix : <http://koa.framework/bridge#> .",
            "@prefix koa: <http://koa.framework/ontology#> .",
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .",
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
            "",
            "# Semantic Bridge - Maps competency questions to ontology concepts",
            ""
        ]
        
        # Add question mappings
        if 'competency_questions' in requirements:
            question_count = 0
            for i, q in enumerate(requirements['competency_questions'], 1):
                # Handle both string and dict formats
                if isinstance(q, str):
                    qid = f'q{i}'
                    text = q
                else:
                    qid = q.get('id', f'q{i}')
                    text = q.get('question') or q.get('text') or q.get('label') or ''
                
                # Skip header lines
                if text.startswith('PERGUNTAS DE COMPETÊNCIA'):
                    continue
                    
                # Clean question text (remove numbering like "1. ")
                clean_text = text.strip()
                if clean_text and clean_text[0].isdigit():
                    parts = clean_text.split('. ', 1)
                    if len(parts) == 2:
                        clean_text = parts[1]
                
                if clean_text:
                    question_count += 1
                    bridge_lines.append(f":{qid} a :CompetencyQuestion ;")
                    bridge_lines.append(f'    rdfs:label "{clean_text}" ;')
                    
                    # Try to map to ontology concepts based on keywords
                    mapped_concepts = self._map_question_to_concepts(clean_text, classes)
                    if mapped_concepts:
                        bridge_lines.append(f'    :mapsTo {", ".join(f"koa:{c}" for c in mapped_concepts)} ;')
                    
                    bridge_lines.append(f'    :questionNumber {question_count} .')
                    bridge_lines.append("")
        
        return "\n".join(bridge_lines)
    
    def _extract_classes_from_ttl(self, ttl_content: str) -> list:
        """Extract class and property names from TTL ontology."""
        import re
        elements = []
        
        # Look for classes: ":ClassName rdf:type owl:Class"
        class_pattern = r':(\w+)\s+(?:rdf:type|a)\s+owl:Class'
        classes = re.findall(class_pattern, ttl_content)
        elements.extend(classes)
        
        # Look for properties: ":propertyName rdf:type owl:*Property"
        prop_pattern = r':(\w+)\s+(?:rdf:type|a)\s+owl:\w+Property'
        properties = re.findall(prop_pattern, ttl_content)
        elements.extend(properties)
        
        return list(set(elements))
    
    def _map_question_to_concepts(self, question: str, concepts: list) -> list:
        """Map questions to ontology concepts based on keywords."""
        mapped = []
        question_lower = question.lower()
        
        # Direct keyword to ontology property mapping
        keyword_map = {
            'valor': ['valor_total', 'valor_estimado'],
            'data de início': ['data_inicio'],
            'data de término': ['data_fim'],
            'data fim': ['data_fim'],
            'prazo': ['prazo_vigencia'],
            'vigência': ['prazo_vigencia'],
            'contratante': ['contratante'],
            'contratada': ['contratada'],
            'contrato': ['contrato'],
            'objeto': ['objeto'],
            'pagamento': ['forma_de_pagamento'],
            'cnpj': ['cnpj'],
            'licença': ['quantidade_licenças'],
            'licenças': ['quantidade_licenças'],
            'cláusula': ['clausula_primeira', 'clausula_segunda', 'clausula_terceira']
        }
        
        for keyword, related_concepts in keyword_map.items():
            if keyword in question_lower:
                for concept in related_concepts:
                    if concept in concepts:
                        mapped.append(concept)
        
        return list(set(mapped))
    
    def _generate_bridge_with_llm(
        self,
        requirements_file: str,
        ontology_file: str,
        knowledge_docs: list | None = None,
        use_local_llm: bool = False,
        gemini_model: str | None = None,
        api_key_env: str | None = None,
    ) -> str:
        """
        Generate semantic bridge using LLM (like notebook 5).
        Creates a rich OWL/Turtle ontology that bridges competency questions to domain ontology.
        """
        import yaml
        from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
        
        # Read requirements
        with open(requirements_file, 'r') as f:
            requirements_yaml = f.read()
        
        # Read ontology
        with open(ontology_file, 'r') as f:
            ontology_ttl = f.read()
        
        # Get sample knowledge document if available
        sample_knowledge = ""
        if knowledge_docs and len(knowledge_docs) > 0:
            # Try to read first .pl file from knowledge docs
            for doc in knowledge_docs[:1]:  # Just first one as example
                try:
                    with open(doc, 'r') as f:
                        sample_knowledge = f.read()[:2000]  # First 2000 chars
                        break
                except:
                    pass
        
        # Build prompt (domain-agnostic, based on notebook 5)
        prompt = self._build_semantic_bridge_prompt(
            ontology_ttl, 
            requirements_yaml, 
            sample_knowledge
        )
        
        print(f"  Generating semantic bridge with LLM (this may take a minute)...")

        if use_local_llm:
            llm = LocalLLMAdapter()
            bridge_ttl = llm.generate(
                prompt,
                system_prompt=SEMANTIC_BRIDGE_SYSTEM,
                max_tokens=4000,
                temperature=0.3
            )
        else:
            import os
            import google.generativeai as genai

            env_name = api_key_env or "GOOGLE_API_KEY"
            api_key = os.environ.get(env_name) or os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
            if not api_key:
                raise ValueError(f"Missing Gemini API key in env var {env_name} (or GOOGLE_API_KEY/GEMINI_API_KEY)")

            genai.configure(api_key=api_key)
            model_name = gemini_model or os.environ.get("GEMINI_MODEL") or "gemini-2.0-flash-lite"
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                f"{SEMANTIC_BRIDGE_SYSTEM}\n\n{prompt}"
            )
            bridge_ttl = getattr(response, "text", "") or ""
        
        # Clean response (remove markdown code blocks if present)
        bridge_ttl = bridge_ttl.strip()
        if bridge_ttl.startswith('```'):
            lines = bridge_ttl.split('\n')
            bridge_ttl = '\n'.join(lines[1:-1] if lines[-1].strip() == '```' else lines[1:])
        
        return bridge_ttl
    
    def _build_semantic_bridge_prompt(self, ontology_ttl: str, requirements_yaml: str, sample_knowledge: str) -> str:
        """Build prompt for LLM to generate semantic bridge (uses centralized template)."""
        
        sample_block = build_sample_knowledge_block(sample_knowledge) if sample_knowledge else ""
        
        return SEMANTIC_BRIDGE_PROMPT.format(
            ontology_ttl=ontology_ttl,
            requirements_yaml=requirements_yaml,
            sample_knowledge_block=sample_block
        )
