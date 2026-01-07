import os
import re
from typing import Any

import yaml

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.job import Job


QUESTION_RE = re.compile(r"^\s*(\d+[\.\)\-\:])\s*(.*)$")


class CompetencyQuestionParser:
    """Parser for competency questions + optional definitions (Notebook 4)."""

    def parse_questions_with_definitions(self, text: str) -> list[dict[str, str]]:
        lines = text.splitlines()
        blocks: list[dict[str, str]] = []
        current_question: str | None = None
        current_definition_lines: list[str] = []

        def push_block() -> None:
            if not current_question:
                return
            definition = "\n".join(current_definition_lines).strip()
            blocks.append({"question": current_question, "definition": definition})

        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue

            # Ignore markdown-ish headers and comments before the first question
            if current_question is None and (line.startswith("#") or line.upper().startswith("PERGUNTAS")):
                continue

            match = QUESTION_RE.match(line)
            if match:
                # Found a new question
                if current_question:
                    push_block()

                current_question = match.group(2).strip()
                current_definition_lines = []
                continue

            # Definition lines (only if we already have a question)
            if current_question:
                current_definition_lines.append(line)

        push_block()
        return blocks

    def parse_file(self, input_file: str) -> list[dict[str, str]]:
        with open(input_file, "r", encoding="utf-8") as f:
            raw = f.read()
        return self.parse_questions_with_definitions(raw)

    def build_yaml(self, parsed_blocks: list[dict[str, str]], domain: str, language: str) -> dict[str, Any]:
        cq_list: list[dict[str, str]] = []
        for idx, block in enumerate(parsed_blocks, start=1):
            cq_id = f"cq_{idx:03d}"
            cq_list.append(
                {
                    "id": cq_id,
                    "question": block.get("question", "").strip(),
                    "definition": block.get("definition", "").strip(),
                }
            )
        return {
            "domain": domain,
            "language": language,
            "competency_questions": cq_list,
        }


class SemanticUnpackingJob(Job):
    """
    Job for unpacking semantic requirements from a text file into YAML.
    
    Expects in Box:
        - competency_questions_file: Path to questions file
        - output_dir: Directory to save YAML
    """
    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """
        Validates if the input file exists.
        """
        input_file = getattr(box, 'competency_questions_file', None)
        return input_file and os.path.isfile(input_file)

    def execute(self, box: Box) -> Box:
        """
        Executes the semantic unpacking process.
        """
        print("Executing Semantic Unpacking Job...")
        
        input_file = box.competency_questions_file
        output_dir = box.output_dir
        
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        domain = getattr(box, 'domain', 'contracts')
        language = getattr(box, 'language', 'pt')

        parser = CompetencyQuestionParser()
        parsed = parser.parse_file(input_file)
        yaml_data = parser.build_yaml(parsed, domain=domain, language=language)
        
        yaml_filename = "koa_semantic_requirements.yml"
        yaml_filepath = os.path.join(output_dir, yaml_filename)
        
        with open(yaml_filepath, 'w', encoding='utf-8') as f:
            yaml.safe_dump(
                yaml_data,
                f,
                sort_keys=False,
                allow_unicode=True
            )
            
        box.semantic_requirements_file = yaml_filepath
        print(f"  Generated semantic requirements file: {yaml_filepath}")
        print("Semantic Unpacking Job finished.")
        return box
