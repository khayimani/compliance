from typing import List, Optional, Literal
from pydantic import BaseModel, Field

class Segment(BaseModel):
    start: float
    end: float
    text: str
    speaker: str = Field(..., description="Speaker identifier, e.g., 'Agent' or 'Client'")

class Transcript(BaseModel):
    segments: List[Segment]
    duration: float
    language: str

class RiskFlag(BaseModel):
    category: str = Field(..., description="e.g. 'Guaranteed Returns', 'Pressure Selling'")
    confidence: float = Field(..., ge=0.0, le=1.0)
    transcript_excerpt: str
    timestamp_start: float
    timestamp_end: float
    regulation_reference: Optional[str] = None
    explanation: str
    source: Literal["Rules", "LLM", "ML"]
    metadata: Optional[dict] = Field(default_factory=dict, description="Optional metadata from layer processors")

class AnalysisResult(BaseModel):
    flags: List[RiskFlag]
    metadata: dict
