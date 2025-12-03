from .box import Box
from .job import Job
from typing import List

class Pipeline:
    """
    A class to represent a pipeline of jobs.
    """

    def __init__(self, jobs: List[Job]):
        self.jobs = jobs

    def run(self, box: Box) -> Box:
        """
        Run the pipeline.
        
        :param box: The initial data box.
        :return: The final data box.
        """
        for job in self.jobs:
            if job.validate(box):
                box = job.execute(box)
            else:
                print(f"Skipping job {job.__class__.__name__} due to validation failure.")
        return box
