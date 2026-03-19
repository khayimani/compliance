import logging
import os
import requests
from typing import Optional
from .models import RiskFlag

logger = logging.getLogger("LLMClient")

class LLMClient:
    def __init__(self, 
                 base_url: str = None,
                 model_name: str = "llama-3-8b-quantized",
                 timeout: int = 30,
                 max_retries: int = 2):
        """
        Initialize vLLM client.
        
        Args:
            base_url: vLLM server URL (e.g., "http://localhost:8000/v1")
            model_name: Model name to use for inference
            timeout: Request timeout in seconds
            max_retries: Maximum number of retries for failed requests
        """
        self.base_url = base_url or os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1")
        self.model_name = model_name
        self.timeout = timeout
        self.max_retries = max_retries
        self.completions_url = f"{self.base_url}/completions"
        
        logger.info(f"Initialized LLM client: {self.base_url}, model: {model_name}")

    def analyze_context(self, transcript_text: str, speaker: str) -> Optional[RiskFlag]:
        """
        Analyze transcript text for compliance risks using vLLM.
        
        Args:
            transcript_text: The text to analyze
            speaker: Speaker identifier (e.g., "Agent", "Client")
            
        Returns:
            RiskFlag if a risk is detected, None otherwise
        """
        # Construct the prompt for the LLM
        prompt = self._build_analysis_prompt(transcript_text, speaker)
        
        # Call vLLM API
        try:
            response = self._call_vllm(prompt)
            
            # Parse the response and extract risk information
            risk_flag = self._parse_response(response, transcript_text)
            
            if risk_flag:
                logger.info(f"Risk detected: {risk_flag.category} (confidence: {risk_flag.confidence})")
            
            return risk_flag
            
        except Exception as e:
            logger.error(f"LLM analysis failed: {e}")
            # Fallback to rule-based detection if LLM fails
            return self._fallback_detection(transcript_text)
    
    def _build_analysis_prompt(self, text: str, speaker: str) -> str:
        """Build the prompt for compliance analysis."""
        return f"""You are a compliance analyst for CySEC-regulated financial brokers. Analyze the following conversation excerpt for potential violations of MiFID II regulations.

Speaker: {speaker}
Text: "{text}"

Identify any compliance risks in the following categories:
- Pressure Selling: Creating artificial urgency or scarcity
- Misleading Information: False or exaggerated claims
- Suitability Violations: Recommending unsuitable products
- Best Execution Failures: Not seeking best execution

If a risk is found, respond in this exact format:
RISK_DETECTED
Category: [category name]
Confidence: [0.0-1.0]
Regulation: [e.g., MiFID II Art. 24]
Explanation: [Brief explanation of the violation]

If no risk is found, respond: NO_RISK"""

    def _call_vllm(self, prompt: str) -> str:
        """Make HTTP request to vLLM server."""
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "max_tokens": 256,
            "temperature": 0.1,
            "top_p": 0.9,
            "stop": ["NO_RISK", "\n\n"]
        }
        
        for attempt in range(self.max_retries + 1):
            try:
                response = requests.post(
                    self.completions_url,
                    json=payload,
                    timeout=self.timeout
                )
                response.raise_for_status()
                
                result = response.json()
                return result["choices"][0]["text"].strip()
                
            except requests.exceptions.RequestException as e:
                if attempt < self.max_retries:
                    logger.warning(f"vLLM request failed (attempt {attempt + 1}/{self.max_retries + 1}): {e}")
                    continue
                else:
                    raise
                    
    def _parse_response(self, response: str, original_text: str) -> Optional[RiskFlag]:
        """Parse LLM response and create RiskFlag if risk detected."""
        if "NO_RISK" in response or "RISK_DETECTED" not in response:
            return None
            
        try:
            lines = response.split("\n")
            category = None
            confidence = 0.7  # Default
            regulation = None
            explanation = None
            
            for line in lines:
                if line.startswith("Category:"):
                    category = line.split(":", 1)[1].strip()
                elif line.startswith("Confidence:"):
                    try:
                        confidence = float(line.split(":", 1)[1].strip())
                    except ValueError:
                        pass
                elif line.startswith("Regulation:"):
                    regulation = line.split(":", 1)[1].strip()
                elif line.startswith("Explanation:"):
                    explanation = line.split(":", 1)[1].strip()
            
            if category and explanation:
                return RiskFlag(
                    category=category,
                    confidence=confidence,
                    transcript_excerpt=original_text[:500],  # Limit excerpt length
                    timestamp_start=0.0,
                    timestamp_end=0.0,
                    regulation_reference=regulation,
                    explanation=explanation,
                    source="LLM"
                )
                
        except Exception as e:
            logger.error(f"Failed to parse LLM response: {e}")
            
        return None
    
    def _fallback_detection(self, text: str) -> Optional[RiskFlag]:
        """Fallback rule-based detection when LLM is unavailable."""
        lower_text = text.lower()
        
        # Simple heuristics
        if "special offer" in lower_text and "expires" in lower_text:
            return RiskFlag(
                category="Pressure Selling",
                confidence=0.65,
                transcript_excerpt=text[:500],
                timestamp_start=0.0,
                timestamp_end=0.0,
                regulation_reference="MiFID II Art. 24",
                explanation="Potential artificial urgency detected (fallback detection).",
                source="Rules"
            )
        
        return None

