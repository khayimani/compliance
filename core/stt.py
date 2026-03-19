"""
Speech-to-Text (STT) Module
Handles audio transcription using OpenAI Whisper (faster-whisper implementation).
"""

import os
import logging
from typing import List, Dict, Any, Optional
from faster_whisper import WhisperModel
from core.models import Transcript, Segment

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("STT")

class WhisperTranscriber:
    def __init__(self, model_size: str = "tiny", device: str = "auto", compute_type: str = "int8"):
        """
        Initialize Whisper model.
        
        Args:
            model_size: tin, base, small, medium, large-v2
            device: "cpu" or "cuda" (or "auto")
            compute_type: "int8", "float16", "float32"
        """
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.model = None
        
        # Load model immediately or lazy load? Lazy load is better for startup time.
        logger.info(f"Initialized WhisperTranscriber configuration: {model_size} on {device}")

    def _load_model(self):
        if self.model is None:
            logger.info(f"Loading Whisper model '{self.model_size}'...")
            try:
                self.model = WhisperModel(
                    self.model_size, 
                    device=self.device, 
                    compute_type=self.compute_type
                )
                logger.info("Whisper model loaded successfully.")
            except Exception as e:
                logger.error(f"Failed to load Whisper model: {e}")
                raise

    def transcribe(self, audio_path: str, language: str = "en") -> Transcript:
        """
        Transcribe audio file using Whisper.
        
        Args:
            audio_path: Path to audio file
            language: Language code (e.g., "en")
            
        Returns:
            Transcript object
        """
        self._load_model()
        
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")
            
        logger.info(f"Transcribing {audio_path}...")
        
        try:
            segments_gen, info = self.model.transcribe(
                audio_path, 
                language=language,
                beam_size=5
            )
            
            # Convert generator to list
            segments = list(segments_gen)
            
            result_segments = []
            for segment in segments:
                result_segments.append(Segment(
                    start=segment.start,
                    end=segment.end,
                    text=segment.text.strip(),
                    speaker="Unknown"  # Diarization requires pyannote-audio (future task)
                ))
            
            logger.info(f"Transcription complete. Duration: {info.duration}s")
            
            return Transcript(
                segments=result_segments,
                duration=info.duration,
                language=info.language
            )
            
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise

# Singleton instance for easy import
# In a real heavy-load scenario, this might need a worker pool
transcriber = WhisperTranscriber(
    model_size=os.getenv("WHISPER_MODEL", "tiny"),
    device=os.getenv("WHISPER_DEVICE", "cpu"),
    compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8")
)
