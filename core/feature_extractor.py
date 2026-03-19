"""
Feature Extractor — Linguistic Inputs for ML Flagging Model
===========================================================
Extracts basic linguistic features, proxies for sentiment/tone, and pacing 
measurements from a transcript segment to augment the basic sentence 
embeddings produced by FlagModel.
"""

import re
from typing import Dict, Any


class FeatureExtractor:
    """Extracts linguistic features from textual segments."""

    def __init__(self):
        # A simple list of high-arousal words that often correlate with hard-selling 
        self.arousal_words = {
            "now", "hurry", "fast", "huge", "massive", "guaranteed", 
            "secret", "insider", "exclusive", "limited", "today"
        }
        
    def extract_segment_features(self, text: str, duration_seconds: float) -> Dict[str, Any]:
        """
        Extract features from a single spoken segment.
        
        Args:
            text: The spoken words.
            duration_seconds: The length of the segment in seconds.
            
        Returns:
            Dictionary containing token count, pacing, arousal matches, and length.
        """
        words = [w.lower() for w in re.findall(r"\b\w+\b", text)]
        num_words = len(words)
        
        # Avoid division by zero
        safe_duration = max(duration_seconds, 0.1)
        words_per_minute = (num_words / safe_duration) * 60
        
        # Count arousal keyword density
        arousal_matches = sum(1 for w in words if w in self.arousal_words)
        
        return {
            "num_words": num_words,
            "duration_seconds": round(duration_seconds, 2),
            "words_per_minute": round(words_per_minute, 1),
            "arousal_word_count": arousal_matches,
            "arousal_density": round(arousal_matches / max(num_words, 1), 3),
            "is_interruption": duration_seconds < 1.5 and num_words < 5, 
        }

    def summarize_transcript(self, transcript) -> Dict[str, Any]:
        """
        Aggregate features across an entire transcript.
        
        Args:
            transcript: A core.models.Transcript object
            
        Returns:
            Dictionary of aggregate linguistic patterns.
        """
        agent_words = 0
        client_words = 0
        
        for segment in transcript.segments:
            word_count = len(re.findall(r"\b\w+\b", segment.text))
            if segment.speaker == "Agent":
                agent_words += word_count
            else:
                client_words += word_count
                
        total_words = agent_words + client_words
                
        return {
            "agent_talk_ratio": round(agent_words / max(total_words, 1), 2),
            "total_words": total_words,
            "duration": transcript.duration
        }
