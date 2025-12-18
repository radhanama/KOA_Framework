"""
TextToPrologJob - Extract structured information from text and generate Prolog facts

Uses LLM to analyze text and extract entities, relations, and domain facts in Prolog format.
"""
import logging
from typing import Optional, List, Dict, Any
from ..job import Job
from ..box import Box

logger = logging.getLogger(__name__)


class TextToPrologJob(Job):
    """
    Generic job to extract structured information from text and generate Prolog facts.
    
    This job:
    1. Reads text documents from box.artifacts
    2. Uses LLM to extract entities, relations, and facts
    3. Generates Prolog predicates with confidence scores
    4. Stores results in box.artifacts
    
    Box input:
        - documents: List of dicts with text fields (e.g., [{'titulo': ..., 'abstract': ...}])
        - text_fields: List of field names to combine (default: ['titulo', 'abstract'])
        - llm_provider: LLM provider instance (e.g., OllamaProvider, GeminiProvider)
        
    Box output:
        - prolog_facts: List of generated Prolog facts
        - prolog_code: Complete Prolog code as string
        - extraction_stats: Statistics about extraction
    
    Configuration:
        - text_fields: Fields to extract and combine from documents
        - max_documents: Maximum number of documents to process (None = all)
        - confidence_threshold: Minimum confidence for facts (0.0-1.0)
        - domain_context: Additional context for LLM (e.g., "academic papers")
        - prompt_template: Custom prompt template for LLM
    
    Example:
        job = TextToPrologJob(
            text_fields=['titulo', 'abstract', 'keywords'],
            max_documents=100,
            confidence_threshold=0.7,
            domain_context="academic research papers in computer science"
        )
    """
    
    def __init__(
        self,
        text_fields: Optional[List[str]] = None,
        max_documents: Optional[int] = None,
        confidence_threshold: float = 0.7,
        domain_context: str = "",
        prompt_template: Optional[str] = None
    ):
        """
        Initialize the job.
        
        Args:
            text_fields: List of field names to extract from documents
            max_documents: Maximum documents to process (None = all)
            confidence_threshold: Minimum confidence for facts (0.0-1.0)
            domain_context: Additional domain context for LLM
            prompt_template: Custom prompt template (uses default if None)
        """
        super().__init__()
        self.text_fields = text_fields or ['titulo', 'abstract']
        self.max_documents = max_documents
        self.confidence_threshold = confidence_threshold
        self.domain_context = domain_context
        self.prompt_template = prompt_template or self._get_default_prompt()
    
    def _get_default_prompt(self) -> str:
        """Get default prompt template for extraction."""
        return """Analise o texto abaixo e extraia informações estruturadas em formato Prolog.

TEXTO:
{text}

INSTRUÇÕES:
1. Identifique entidades principais (conceitos, objetos, agentes)
2. Identifique relações entre entidades
3. Gere predicados Prolog com formato: predicado(entidade1, entidade2, confianca).
4. Use snake_case para nomes de predicados e underscores para espaços
5. Confiança deve ser um float entre 0.0 e 1.0
6. Use predicados semânticos como: utiliza, beneficia, analisa, demonstra, etc.

DOMÍNIO: {domain_context}

FORMATO DE SAÍDA:
Retorne APENAS os predicados Prolog, um por linha, sem explicações.
Exemplo:
utiliza('Aprendizado_de_Maquina', 'Redes_Neurais', 0.95).
beneficia('Telemedicina', 'Pacientes_Rurais', 0.90).
analisa('Artigo', 'Impacto_Ambiental', 0.85).

PREDICADOS PROLOG:"""
    
    def validate(self, box: Box) -> bool:
        """
        Validate that required data is in the box.
        
        Args:
            box: Box with artifacts
            
        Returns:
            True if documents and llm_provider are present
        """
        if 'documents' not in box.artifacts:
            logger.warning("documents not found in box.artifacts")
            return False
        
        if 'llm_provider' not in box.artifacts:
            logger.warning("llm_provider not found in box.artifacts")
            return False
        
        documents = box.artifacts['documents']
        if not documents:
            logger.warning("documents list is empty")
            return False
        
        return True
    
    def execute(self, box: Box) -> Box:
        """
        Extract structured information and generate Prolog facts.
        
        Args:
            box: Box with artifacts
            
        Returns:
            Updated box with prolog_facts and prolog_code
        """
        documents = box.artifacts['documents']
        llm_provider = box.artifacts['llm_provider']
        
        # Limit documents if specified
        if self.max_documents:
            documents = documents[:self.max_documents]
        
        logger.info(f"Processing {len(documents)} documents for Prolog extraction")
        
        all_facts = []
        stats = {
            'total_documents': len(documents),
            'processed': 0,
            'facts_extracted': 0,
            'facts_filtered': 0,
            'errors': 0
        }
        
        for idx, doc in enumerate(documents):
            try:
                # Extract and combine text fields
                text_parts = []
                for field in self.text_fields:
                    value = doc.get(field)
                    if value:
                        text_parts.append(f"{field.upper()}: {value}")
                
                if not text_parts:
                    logger.debug(f"Document {idx} has no text in specified fields")
                    continue
                
                combined_text = "\n\n".join(text_parts)
                
                # Generate prompt
                prompt = self.prompt_template.format(
                    text=combined_text,
                    domain_context=self.domain_context
                )
                
                # Call LLM
                response = llm_provider.generate(prompt)
                
                # Parse Prolog facts from response
                facts = self._parse_prolog_facts(response, doc)
                
                # Filter by confidence
                filtered_facts = [
                    f for f in facts 
                    if f.get('confidence', 0.0) >= self.confidence_threshold
                ]
                
                all_facts.extend(filtered_facts)
                
                stats['processed'] += 1
                stats['facts_extracted'] += len(facts)
                stats['facts_filtered'] += len(filtered_facts)
                
                if (idx + 1) % 10 == 0:
                    logger.info(f"Processed {idx + 1}/{len(documents)} documents")
                
            except Exception as e:
                logger.warning(f"Error processing document {idx}: {e}")
                stats['errors'] += 1
        
        # Generate Prolog code
        prolog_code = self._generate_prolog_code(all_facts)
        
        # Store in box
        box.artifacts['prolog_facts'] = all_facts
        box.artifacts['prolog_code'] = prolog_code
        box.artifacts['extraction_stats'] = stats
        
        logger.info(f"Extraction complete: {stats['facts_filtered']} facts from {stats['processed']} documents")
        logger.info(f"Filtered out {stats['facts_extracted'] - stats['facts_filtered']} low-confidence facts")
        
        return box
    
    def _parse_prolog_facts(self, llm_response: str, source_doc: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Parse Prolog facts from LLM response.
        
        Args:
            llm_response: Raw LLM response text
            source_doc: Source document for metadata
            
        Returns:
            List of parsed facts as dicts
        """
        facts = []
        lines = llm_response.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            
            # Skip empty lines and comments
            if not line or line.startswith('%') or line.startswith('#'):
                continue
            
            # Try to parse Prolog predicate: pred(arg1, arg2, conf).
            try:
                if '(' not in line or ')' not in line:
                    continue
                
                # Extract predicate name
                predicate = line[:line.index('(')].strip()
                
                # Extract arguments (between parentheses)
                args_part = line[line.index('(') + 1:line.rindex(')')].strip()
                
                # Split by comma (simple parser - doesn't handle nested structures)
                args = [arg.strip().strip("'\"") for arg in args_part.split(',')]
                
                if len(args) >= 2:
                    # Last argument is confidence if it's a number
                    try:
                        confidence = float(args[-1])
                        entities = args[:-1]
                    except ValueError:
                        # No confidence score, assume 0.8
                        confidence = 0.8
                        entities = args
                    
                    facts.append({
                        'predicate': predicate,
                        'entities': entities,
                        'confidence': confidence,
                        'source': source_doc.get('titulo', 'unknown'),
                        'raw': line
                    })
            
            except Exception as e:
                logger.debug(f"Failed to parse line: {line} - {e}")
                continue
        
        return facts
    
    def _generate_prolog_code(self, facts: List[Dict[str, Any]]) -> str:
        """
        Generate complete Prolog code from facts.
        
        Args:
            facts: List of fact dictionaries
            
        Returns:
            Prolog code as string
        """
        lines = [
            "% Prolog facts extracted from text using LLM",
            "% Generated by TextToPrologJob",
            "%",
            ""
        ]
        
        # Group by predicate
        by_predicate = {}
        for fact in facts:
            pred = fact['predicate']
            if pred not in by_predicate:
                by_predicate[pred] = []
            by_predicate[pred].append(fact)
        
        # Generate facts grouped by predicate
        for predicate in sorted(by_predicate.keys()):
            lines.append(f"% Predicate: {predicate}")
            lines.append("")
            
            for fact in by_predicate[predicate]:
                # Reconstruct Prolog fact
                entities_str = ", ".join(
                    f"'{ent}'" if ' ' in ent else ent 
                    for ent in fact['entities']
                )
                conf = fact['confidence']
                
                prolog_fact = f"{predicate}({entities_str}, {conf:.2f})."
                lines.append(prolog_fact)
            
            lines.append("")
        
        return "\n".join(lines)
