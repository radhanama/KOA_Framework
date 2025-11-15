from typing import List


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
