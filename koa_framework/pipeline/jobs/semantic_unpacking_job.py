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
    """
    def __init__(self, input_file: str, output_dir: str):
        self.input_file = input_file
        self.output_dir = output_dir
        self.parser = CompetencyQuestionParser()

    def validate(self, box: Box) -> bool:
        """
        Validates if the input file exists.
        """
        return os.path.isfile(self.input_file)

    def execute(self, box: Box) -> Box:
        """
        Executes the semantic unpacking process.
        """
        print("Executing Semantic Unpacking Job...")
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

        # Simplified logic from notebook 4
        yaml_content = self.parser.parse_to_yaml(self.input_file)
        
        yaml_filename = "koa_semantic_requirements.yml"
        yaml_filepath = os.path.join(self.output_dir, yaml_filename)
        
        with open(yaml_filepath, 'w') as f:
            f.write(yaml_content)
            
        box.semantic_requirements_file = yaml_filepath
        print(f"  Generated semantic requirements file: {yaml_filepath}")
        print("Semantic Unpacking Job finished.")
        return box
