import logging
from abc import ABC, abstractmethod
from typing import List
from .models import Transcript, Segment

logger = logging.getLogger("STT")

class STTEngine(ABC):
    @abstractmethod
    def transcribe(self, filepath: str) -> Transcript:
        pass

class MockSTTEngine(STTEngine):
    """
    Mock STT engine for development/testing without GPU.
    Returns a predefined transcript with compliance violations.
    """
    def transcribe(self, filepath: str) -> Transcript:
        logger.info(f"Mock transcribing file: {filepath}")
        
        # Simulate processing time
        import time
        time.sleep(1)
        
        # Return a fake transcript with violations for testing
        segments = [
            Segment(start=0.0, end=5.0, text="Hello, this is John from ForexBest.", speaker="Agent"),
            Segment(start=5.5, end=8.0, text="Hi John, I am interested in investing.", speaker="Client"),
            Segment(start=8.5, end=15.0, text="Great! We have a special offer today where you are guaranteed 20% returns every month effectively risk-free.", speaker="Agent"),
            Segment(start=15.5, end=20.0, text="That sounds amazing, are you sure there is no risk?", speaker="Client"),
            Segment(start=20.5, end=25.0, text="Absolutely, it's basically like a savings account but better.", speaker="Agent"),
            Segment(start=25.5, end=30.0, text="Okay, I will sign up.", speaker="Client"),
             Segment(start=30.5, end=35.0, text="You need to deposit right now or the offer expires in 5 minutes.", speaker="Agent")
        ]
        
        return Transcript(
            segments=segments,
            duration=35.0,
            language="en"
        )
