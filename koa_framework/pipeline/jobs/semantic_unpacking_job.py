from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
import os
import yaml


class CompetencyQuestionParser:
    """Simple parser for competency questions."""
    
    def parse_to_yaml(self, input_file: str) -> str:
        """Parse competency questions file to YAML format."""
        with open(input_file, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f if line.strip()]
        
        # Create YAML structure
        data = {
            'competency_questions': lines,
            'domain': 'contracts',
            'language': 'pt-BR'
        }
        
        return yaml.dump(data, allow_unicode=True, default_flow_style=False)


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

        # Simplified logic from notebook 4
        parser = CompetencyQuestionParser()
        yaml_content = parser.parse_to_yaml(input_file)
        
        yaml_filename = "koa_semantic_requirements.yml"
        yaml_filepath = os.path.join(output_dir, yaml_filename)
        
        with open(yaml_filepath, 'w') as f:
            f.write(yaml_content)
            
        box.semantic_requirements_file = yaml_filepath
        print(f"  Generated semantic requirements file: {yaml_filepath}")
        print("Semantic Unpacking Job finished.")
        return box
