from typing import List
import yaml


class CompetencyQuestionsLoader:
    """Carrega perguntas de competência a partir de um arquivo texto.

    Inspirado na criação de KOA_competency_questions.txt em poc/KOA_Onboarding_Gemini.ipynb.
    """

    def __init__(self, path: str):
        self.path = path

    def load(self) -> List[str]:
        """Retorna a lista de perguntas de competência (linhas não vazias)."""
        questions: List[str] = []
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                q = line.strip()
                if q:
                    questions.append(q)
        return questions


class CompetencyQuestionParser:
    """
    Parser for converting competency questions from text format to structured YAML.
    This class is used by the SemanticUnpackingJob.
    """
    
    def __init__(self):
        pass
    
    def parse_to_yaml(self, input_file: str) -> str:
        """
        Parse a text file with competency questions and convert to YAML format.
        
        Expected input format:
        - Lines starting with "Domain:" define the domain
        - Lines starting with "Language:" define the language
        - Other non-empty lines are treated as competency questions
        
        Args:
            input_file: Path to the input text file
        
        Returns:
            YAML formatted string with structured semantic requirements
        """
        domain = "contracts"  # default
        language = "pt-BR"    # default
        questions = []
        
        with open(input_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                if line.lower().startswith('domain:'):
                    domain = line.split(':', 1)[1].strip()
                elif line.lower().startswith('language:'):
                    language = line.split(':', 1)[1].strip()
                else:
                    # It's a question
                    questions.append(line)
        
        # Create structured YAML
        data = {
            'domain': domain,
            'language': language,
            'competency_questions': questions
        }
        
        return yaml.dump(data, allow_unicode=True, default_flow_style=False)
