"""
Clarification Engine for handling ambiguous queries.

This module implements the clarification logic from Notebook 6,
which generates clarification questions when user queries are vague or incomplete.
"""

from typing import Dict, Any, List, Optional

import os
import yaml

from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter


class ClarificationEngine:
    """
    Engine for detecting ambiguity and generating clarification questions.
    
    Accepts any LLM with .generate_content(prompt) → response.text.
    If no model is provided, auto-detects local LLM → Ollama → Gemini.
    """
    
    def __init__(
        self,
        semantic_requirements_file: str | None = None,
        use_local_llm: bool = True,
        llm_model: object = None,
        gemini_model: str = "gemini-2.0-flash-lite",
        api_key_env: str = "GOOGLE_API_KEY",
    ):
        """
        Initialize the clarification engine.
        
        Args:
            semantic_requirements_file: Path to YAML with competency questions
            use_local_llm: Try LocalLLMAdapter first (legacy)
            llm_model: Pre-configured model with .generate_content() interface
            gemini_model: Gemini model name (legacy fallback)
            api_key_env: Env var for Gemini API key
        """
        self.use_local_llm = use_local_llm
        self.gemini_model = gemini_model
        self.api_key_env = api_key_env

        # External model takes priority
        self._external_model = llm_model
        self.llm = LocalLLMAdapter() if use_local_llm else None
        self._gemini = None
        self.semantic_requirements = None
        self.competency_questions = []
        
        if semantic_requirements_file:
            self.load_semantic_requirements(semantic_requirements_file)
    
    def load_semantic_requirements(self, file_path: str) -> None:
        """Load competency questions from YAML file."""
        with open(file_path, 'r', encoding='utf-8') as f:
            self.semantic_requirements = yaml.safe_load(f)
            self.competency_questions = self.semantic_requirements.get('competency_questions', [])

    def _generate(self, prompt: str, system_prompt: str, max_tokens: int = 200, temperature: float = 0.3) -> str:
        # 1. Use external model if provided (Ollama, Gemini, anything)
        if self._external_model is not None:
            combined = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
            response = self._external_model.generate_content(combined)
            return getattr(response, "text", "") or ""

        # 2. Try local LLM adapter
        if self.use_local_llm and self.llm:
            return self.llm.generate(
                prompt,
                system_prompt=system_prompt,
                max_tokens=max_tokens,
                temperature=temperature,
            )

        # 3. Gemini fallback
        if self._gemini is None:
            try:
                import google.generativeai as genai
            except ImportError:
                raise RuntimeError(
                    "No LLM available. Pass llm_model, enable local LLM, "
                    "or install google-generativeai."
                )

            api_key = os.environ.get(self.api_key_env) or os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
            if not api_key:
                raise ValueError(f"Environment variable {self.api_key_env} (or GOOGLE_API_KEY/GEMINI_API_KEY) must be set with the Gemini API key.")
            genai.configure(api_key=api_key)
            self._gemini = genai.GenerativeModel(self.gemini_model)

        response = self._gemini.generate_content(f"{system_prompt}\n\n{prompt}")
        return getattr(response, "text", "") or ""
    
    def needs_clarification(self, user_query: str) -> bool:
        """
        Determine if a user query needs clarification.
        
        Args:
            user_query: The user's natural language question
        
        Returns:
            True if clarification is needed, False otherwise
        """
        system_prompt = """You are a query analysis expert.
Determine if a question is too vague or ambiguous to answer directly.
A question needs clarification if it:
- Uses pronouns without clear antecedents
- Is missing critical context
- Could have multiple valid interpretations
- References entities without clear identification

Answer with only 'YES' or 'NO'."""
        
        prompt = f"""Does this question need clarification before answering?

Question: {user_query}

Answer (YES/NO):"""
        
        response = self._generate(prompt, system_prompt=system_prompt, max_tokens=20)
        return 'YES' in response.upper()
    
    def generate_clarification_questions(
        self, 
        user_query: str,
        max_questions: int = 3
    ) -> List[str]:
        """
        Generate clarification questions for an ambiguous query.
        
        Args:
            user_query: The user's ambiguous question
            max_questions: Maximum number of clarification questions to generate
        
        Returns:
            List of clarification questions
        """
        system_prompt = """You are an expert at identifying ambiguity in questions.
Generate specific clarification questions that would help resolve the ambiguity.
Make questions concrete and actionable."""
        
        # Include competency questions as context
        context = ""
        if self.competency_questions:
            rendered = []
            for item in self.competency_questions[:10]:
                if isinstance(item, dict):
                    rendered.append(item.get('question') or item.get('text') or str(item))
                else:
                    rendered.append(str(item))
            context = f"""
These are the types of questions the system can answer:
{chr(10).join(f'- {q}' for q in rendered)}
"""
        
        prompt = f"""A user asked this question, but it's ambiguous:

Question: {user_query}
{context}

Generate {max_questions} specific clarification questions that would help answer this query accurately.
Format: One question per line, numbered.

Clarification questions:"""
        
        response = self._generate(
            prompt,
            system_prompt=system_prompt,
            max_tokens=500,
            temperature=0.4,
        )
        
        # Parse questions from response
        questions = []
        for line in response.split('\n'):
            line = line.strip()
            # Remove numbering like "1.", "2)", etc.
            if line and any(line.startswith(f"{i}") for i in range(1, 10)):
                clean_line = line.split('.', 1)[-1].split(')', 1)[-1].strip()
                if clean_line and clean_line.endswith('?'):
                    questions.append(clean_line)
        
        return questions[:max_questions]
    
    def refine_query_with_answers(
        self,
        original_query: str,
        clarification_qa: Dict[str, str]
    ) -> str:
        """
        Refine the original query by incorporating clarification answers.
        
        Args:
            original_query: The original ambiguous query
            clarification_qa: Dict mapping clarification questions to user answers
        
        Returns:
            Refined, more specific query
        """
        system_prompt = """You are a query refinement expert.
Combine the original question with clarification answers to create a clear, specific query."""
        
        qa_text = "\n".join(
            f"Q: {q}\nA: {a}" 
            for q, a in clarification_qa.items()
        )
        
        prompt = f"""Original question: {original_query}

Clarifications:
{qa_text}

Generate a refined, specific question that incorporates all the clarifications:"""
        
        refined_query = self._generate(
            prompt,
            system_prompt=system_prompt,
            max_tokens=200,
            temperature=0.2,
        )
        
        return refined_query.strip()
    
    def interactive_clarification(self, user_query: str) -> Optional[str]:
        """
        Interactive clarification process (for CLI/notebook use).
        
        Args:
            user_query: The user's question
        
        Returns:
            Refined query if clarification was needed, None otherwise
        """
        if not self.needs_clarification(user_query):
            print("Query is clear enough to answer directly.")
            return None
        
        print("\n🤔 Your question needs clarification.\n")
        
        clarification_questions = self.generate_clarification_questions(user_query)
        
        if not clarification_questions:
            print("Could not generate clarification questions.")
            return None
        
        clarification_qa = {}
        
        for i, question in enumerate(clarification_questions, 1):
            print(f"{i}. {question}")
            answer = input(f"   Your answer: ").strip()
            if answer:
                clarification_qa[question] = answer
        
        if not clarification_qa:
            return None
        
        refined = self.refine_query_with_answers(user_query, clarification_qa)
        print(f"\n✨ Refined query: {refined}\n")
        
        return refined


class ConversationalQueryEngine:
    """
    Query engine with clarification support.
    
    Integrates the HybridEngine with ClarificationEngine for a complete
    conversational query experience (from Notebook 6).
    """
    
    def __init__(self, hybrid_engine, clarification_engine: ClarificationEngine):
        """
        Initialize conversational query engine.
        
        Args:
            hybrid_engine: The HybridEngine for executing queries
            clarification_engine: The ClarificationEngine for handling ambiguity
        """
        self.hybrid_engine = hybrid_engine
        self.clarification_engine = clarification_engine
        self.conversation_history = []
    
    def query(
        self, 
        user_query: str,
        auto_clarify: bool = False
    ) -> Dict[str, Any]:
        """
        Execute a query with optional automatic clarification.
        
        Args:
            user_query: The user's question
            auto_clarify: If True, attempt automatic clarification
        
        Returns:
            Dict with query results or clarification questions
        """
        # Check if clarification is needed
        needs_clarification = self.clarification_engine.needs_clarification(user_query)
        
        if needs_clarification and not auto_clarify:
            # Generate clarification questions
            clarification_questions = self.clarification_engine.generate_clarification_questions(
                user_query
            )
            
            return {
                'status': 'needs_clarification',
                'original_query': user_query,
                'clarification_questions': clarification_questions
            }
        
        # Query is clear (or auto_clarify is disabled), execute it
        result = self.hybrid_engine.query(user_query)
        
        # Add to conversation history
        self.conversation_history.append({
            'query': user_query,
            'result': result
        })
        
        return {
            'status': 'answered',
            'query': user_query,
            'result': result
        }
    
    def query_with_clarifications(
        self,
        original_query: str,
        clarification_answers: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Execute a query after receiving clarification answers.
        
        Args:
            original_query: The original ambiguous query
            clarification_answers: Dict mapping questions to answers
        
        Returns:
            Query results
        """
        # Refine the query
        refined_query = self.clarification_engine.refine_query_with_answers(
            original_query,
            clarification_answers
        )
        
        # Execute refined query
        result = self.hybrid_engine.query(refined_query)
        
        # Add to history
        self.conversation_history.append({
            'original_query': original_query,
            'clarifications': clarification_answers,
            'refined_query': refined_query,
            'result': result
        })
        
        return {
            'status': 'answered',
            'original_query': original_query,
            'refined_query': refined_query,
            'result': result
        }
