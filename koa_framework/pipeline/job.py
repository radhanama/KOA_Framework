from abc import ABC, abstractmethod
from .box import Box

class Job(ABC):
    """
    Abstract base class for a pipeline job.
    """

    @abstractmethod
    def validate(self, box: Box) -> bool:
        """
        Validate if the job can be executed.
        
        :param box: The data box.
        :return: True if the job can be executed, False otherwise.
        """
        pass

    @abstractmethod
    def execute(self, box: Box) -> Box:
        """
        Execute the job.
        
        :param box: The data box.
        :return: The updated data box.
        """
        pass
