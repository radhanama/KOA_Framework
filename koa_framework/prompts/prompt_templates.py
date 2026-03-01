"""
Prompt Templates for KOA Framework Pipeline

This module contains all prompt templates used across the pipeline stages.
Domain-agnostic prompts are here, domain-specific ones are in instance configs.
"""

# =============================================================================
# STAGE 1: ONBOARDING - Generate initial knowledge models
# =============================================================================

ONBOARDING_GENERATE_MODEL = """You are a knowledge representation and Prolog expert.
Based on the following text, generate a formal Prolog model.

The output should be **only the Prolog code**, without any additional explanatory text.

Text to analyze:
---
{content}
---

Prolog Model:
"""


# =============================================================================
# STAGE 2: ONTOLOGY BOOTSTRAPPING - Extract TBox from models
# =============================================================================
# (This stage uses rule-based extraction, no prompts needed)


# =============================================================================
# STAGE 3: BOOTSTRAP-GUIDED ONBOARDING - Re-generate with structure
# =============================================================================

BOOTSTRAP_GUIDED_GENERATION = """You are a knowledge representation and Prolog expert.
Based on the following ontology definition and the text, generate a formal Prolog model like the example given.

The output should be **only the Prolog code**, without any additional explanatory text, with the corresponding facts on the ontology.
If there are extra facts derived from the text file, append them on the formal Prolog model.

Ontology Definition:
---
{ontology_bootstrap}
---

Example Model (for reference):
---
{model_example}
---

Text to analyze:
---
{content}
---

Prolog Model:
"""


# =============================================================================
# STAGE 4: SEMANTIC UNPACKING - Extract competency questions and requirements
# =============================================================================
# (This stage uses template-based YAML generation or simple extraction)


# =============================================================================
# STAGE 5: SEMANTIC BRIDGE - Create OWL/Turtle integration ontology
# =============================================================================

SEMANTIC_BRIDGE_SYSTEM = """You are an expert in ontology engineering and OWL 2.
Generate only valid Turtle syntax."""


SEMANTIC_BRIDGE_PROMPT = """You are an expert in ontology engineering, OWL 2, and hybrid symbolic–neural knowledge integration.

Your task
=========
Given the following artifacts:

1. A base logical ontology (OWL/Turtle)
   - Defines domain concepts, classes, and properties

2. Competency questions and semantic requirements (YAML)
   - Questions the system should answer
   - Semantic definitions and constraints

3. Optional: sample knowledge model (Prolog)
   - Example of how concepts are instantiated
   - For context only, do not create individuals

Your goal
=========
Produce a **new OWL 2 ontology in Turtle syntax** that acts as a SEMANTIC INTEGRATION ONTOLOGY between:
  (a) the logical models defined by the base ontology, and
  (b) the higher-level semantic notions described in the requirements

The resulting ontology must be **domain-agnostic**:
  - Derive concepts and relations from predicate names and YAML definitions
  - Do not assume specific domain (contracts, cybersecurity, etc.)

Modeling requirements
=====================

1. TBox only:
   - Pure TBox, no individuals or ABox assertions
   - Define only classes, object properties, data properties, and annotation properties

2. Semantic bridge:
   - Create OWL classes for high-level concepts from competency questions
   - Create OWL properties to connect these concepts
   - Link concepts to domain ontology elements

3. Linking to base ontology:
   - For each OWL class/property, link to base ontology concepts using :mapsTo
   - Example: :DomainConcept :mapsTo koa:predicate_name

4. Competency-question alignment:
   - For each competency question, create a :CompetencyQuestion instance
   - Include rdfs:label with question text
   - Include :mapsTo linking to relevant ontology concepts
   - Include :questionNumber for ordering

5. Style and namespaces:
   - Use these prefixes:
     @prefix : <http://koa.framework/bridge#> .
     @prefix koa: <http://koa.framework/ontology#> .
     @prefix owl: <http://www.w3.org/2002/07/owl#> .
     @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
     @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
     @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

6. Output format:
   - Valid Turtle for OWL 2
   - Start with prefix declarations
   - Include exactly one owl:Ontology node
   - Define classes, properties, and annotations
   - Use Turtle comments (#) for clarity
   - Output ONLY Turtle, no extra prose

Inputs
======

Base Ontology (Turtle):
---
{ontology_ttl}
---

Semantic Requirements (YAML):
---
{requirements_yaml}
---

{sample_knowledge_block}

Now, generate the new OWL 2 ontology in Turtle syntax that satisfies the requirements above.
Remember: output ONLY Turtle, with no extra prose.
"""


# =============================================================================
# STAGE 6: QUERY ENGINE - Answer questions with clarifications
# =============================================================================

QUERY_KB_CONTEXT = """You have access to two main sources of knowledge:

1. Logic-based domain models (Prolog-like facts and rules)
   These encode structured knowledge that you must interpret.
   Example snippet (truncated):
   ---
   {prolog_snippet}
   ---

2. A semantic integration ontology in OWL/Turtle
   Defines higher-level concepts and their relationships to logic-level models.
   Example snippet (truncated):
   ---
   {ttl_snippet}
   ---

{competency_questions_block}
"""


QUERY_DECISION_PROMPT = """You are an AI assistant integrated with a logic-based knowledge base (Prolog models)
and a semantic integration ontology (OWL/Turtle).

Your goals are:
  (a) to answer user questions using the available knowledge, and
  (b) when the question is incomplete, ambiguous, or underspecified, to ask a clear
      clarification question instead of answering prematurely.

Knowledge base context:
---
{kb_context}
---

Conversation so far:
---
{history_block}
---

New user question:
---
{user_question}
---

Instructions:

1. Carefully read the user question and the previous context.
2. If the question is too vague, missing essential conditions (e.g., time period, scope, type),
   or could reasonably have multiple different interpretations that would lead to different answers,
   you MUST NOT answer directly. Instead, you MUST ask a clarification question.
3. If the question is sufficiently clear to provide a well-grounded answer based on the knowledge base,
   you should proceed to answer. You can also explain which parts of the knowledge base you used.
4. Never fabricate facts that contradict the models or the ontology. If the knowledge is insufficient,
   say so explicitly.

Output format:
You MUST respond with a single valid JSON object, with no additional text, in the form:

{{
  "mode": "clarify" or "answer",
  "message": "<text to show to the user>",
  "reasoning": "<short explanation of how you decided>"
}}

Make sure the JSON is syntactically valid and does not contain comments.
"""


# =============================================================================
# SEMANTIC REFINEMENT - Refine ontology with requirements
# =============================================================================

SEMANTIC_REFINEMENT_PROMPT = """You are an expert in semantic alignment and Prolog programming.
Your task is to refine an existing Prolog ontology based on a set of semantic requirements.
Do not simply append the requirements. Instead, demonstrate how they establish
new semantic relationships with the existing model.

Base Ontology:
---
{base_ontology}
---

Semantic Requirements to Integrate:
---
{requirements_str}
---

Instructions:
1. Analyze the base ontology structure
2. Identify how each requirement relates to existing predicates
3. Generate an enhanced ontology that:
   - Preserves all original facts
   - Adds new rules/facts from requirements
   - Creates semantic bridges between old and new concepts
   - Maintains Prolog syntax correctness

Output:
Return the complete refined ontology as valid Prolog code, with no additional explanatory text.
"""


# =============================================================================
# Helper functions for building prompts
# =============================================================================

def build_sample_knowledge_block(sample_knowledge: str) -> str:
    """Build optional sample knowledge block for prompts."""
    if not sample_knowledge:
        return ""
    return f"""Sample Knowledge (for context):
---
{sample_knowledge}
---
"""


def build_competency_questions_block(questions: list) -> str:
    """Build competency questions list for query context."""
    if not questions:
        return ""
    
    lines = ["3. A set of competency questions that the system was designed to support:"]
    for i, q in enumerate(questions, 1):
        if isinstance(q, dict):
            qid = q.get('id', f'q{i}')
            text = q.get('question', q.get('text', ''))
            lines.append(f"   - [{qid}] {text}")
        else:
            lines.append(f"   - {q}")
    
    return "\n".join(lines)


def build_conversation_history_block(history: list, max_turns: int = 6) -> str:
    """Build conversation history block for query prompts."""
    if not history:
        return "No previous conversation."
    
    lines = []
    for user_msg, assistant_msg in history[-max_turns:]:
        if user_msg:
            lines.append(f"USER: {user_msg}")
        if assistant_msg:
            lines.append(f"ASSISTANT: {assistant_msg}")
    
    return "\n".join(lines) if lines else "No previous conversation."
