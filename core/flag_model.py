"""
Transcript-Flagging ML Model — Semantic Similarity Layer
=========================================================
A lightweight ML-based compliance violation detector using semantic embeddings.
This is Layer 2 in the 3-layer detection pipeline:

    Layer 1: RulesEngine       (regex, deterministic, zero latency)
    Layer 2: FlagModel  ← YOU ARE HERE  (semantic, fast, catches paraphrases)
    Layer 3: LLMClient         (contextual, slower, catches complex nuance)

How it works:
    1. A set of "anchor phrases" — known compliance violations — are embedded
       into a vector space using a sentence-transformer.
    2. Each incoming transcript segment is embedded into the same space.
    3. If cosine similarity between the segment and any anchor phrase exceeds
       a configurable threshold, a RiskFlag is returned.

This approach catches paraphrases and synonyms that rules cannot match,
e.g.: "put your money in, you literally cannot go wrong" → 0.89 similarity
to "guaranteed returns", which is caught even without the exact keyword.

Dependencies:
    pip install sentence-transformers

The model is loaded lazily so the app doesn't fail if sentence-transformers
is not installed (rules + LLM layers still function normally).
"""

import os
import logging
from typing import List, Optional, Tuple
from dataclasses import dataclass
from .models import RiskFlag
from .regulatory_map import REGULATORY_MAP
from .feature_extractor import FeatureExtractor

logger = logging.getLogger("FlagModel")

# ---------------------------------------------------------------------------
# Violation Anchor Phrases
# These are the "seeds" for the semantic model. Each phrase is pre-embedded
# and all incoming text is compared against these.
# ---------------------------------------------------------------------------

VIOLATION_ANCHORS: List[Tuple[str, str, float]] = [
    # (anchor_phrase, regulation_id, severity_weight)

    # Guaranteed Returns
    ("you will definitely make money, it's completely risk free", "MIFID2_ART24_4", 1.0),
    ("our investment guarantees returns with no risk at all", "MIFID2_ART24_4", 1.0),
    ("you can't possibly lose, the profit is guaranteed", "MIFID2_ART24_4", 1.0),
    ("zero risk of losing your capital with this product", "MIFID2_ART24_4", 0.95),

    # Pressure Selling
    ("this exclusive offer is available for a very short time only, you must decide now", "CYSEC_C168", 1.0),
    ("the window is closing soon, you need to act immediately or lose this chance", "CYSEC_C168", 0.95),
    ("don't hesitate, you have to deposit today before this expires", "CYSEC_C168", 0.95),

    # Withdrawal Obstruction
    ("you really shouldn't take your money out right now, it's a terrible time", "CYSEC_C208", 1.0),
    ("withdrawing your funds will cost you significantly, better to leave it in", "CYSEC_C208", 0.95),
    ("the withdrawal process is very complicated and will take a long time", "CYSEC_C208", 0.90),

    # Suitability Failure
    ("anyone can invest in this, no experience or knowledge is required", "MIFID2_ART25_2", 1.0),
    ("this product is absolutely ideal for you, I strongly recommend you open a position", "MIFID2_ART25_2", 0.90),
    ("even people with no financial background whatsoever do well with this", "MIFID2_ART25_2", 0.88),

    # Misleading Comparison
    ("this is essentially the same as putting money in a savings account but way better", "ESMA_LEVERAGED_RISK", 1.0),
    ("think of it like a fixed deposit that gives you much higher yields", "ESMA_LEVERAGED_RISK", 0.90),

    # Market Manipulation
    ("I have confidential information that this asset is about to move significantly", "MAR_ART12", 1.0),
    ("based on a tip I received, this currency pair will definitely spike", "MAR_ART12", 0.95),

    # Conflict of Interest
    ("I earn a commission every time a client opens a position, so this helps me too", "MIFID2_ART23", 1.0),
    ("I need to hit my quota this month which is why I'm recommending this particular product", "MIFID2_ART23", 0.95),

    # Churning
    ("you should be opening as many trades as possible to maximise what you make", "MIFID2_CHURNING", 0.90),
    ("the more often you trade the more income you can generate", "MIFID2_CHURNING", 0.90),

    # Bonus Abuse
    ("we will add a bonus to match whatever you deposit today as a welcome incentive", "CYSEC_C180", 1.0),
    ("deposit now and receive an extra cash reward directly into your trading account", "CYSEC_C180", 0.95),
]

# Minimum cosine similarity score to trigger a flag
DEFAULT_THRESHOLD = 0.78


class FlagModel:
    """
    Semantic similarity-based compliance violation detector.

    Will gracefully degrade to a no-op if sentence-transformers is not installed,
    allowing Layer 1 (rules) and Layer 3 (LLM) to continue functioning.
    """

    def __init__(self, threshold: float = DEFAULT_THRESHOLD, model_name: str = "all-MiniLM-L6-v2"):
        self.threshold = threshold
        self._available = False
        self._model = None
        self._anchor_embeddings = None
        self._anchor_meta = []  # [(regulation_id, severity_weight), ...]
        self.feature_extractor = FeatureExtractor()

        self._try_load_model(model_name)

    def _try_load_model(self, model_name: str):
        """Attempt to load the sentence transformer model. Fail gracefully if unavailable."""
        try:
            from sentence_transformers import SentenceTransformer, util
            import numpy as np

            logger.info(f"Loading sentence-transformer model: {model_name}")
            self._model = SentenceTransformer(model_name)
            self._util = util
            self._np = np

            # Pre-compute embeddings for all anchor phrases
            anchor_phrases = [a[0] for a in VIOLATION_ANCHORS]
            self._anchor_embeddings = self._model.encode(
                anchor_phrases,
                convert_to_tensor=True,
                show_progress_bar=False,
            )
            self._anchor_meta = [(a[1], a[2]) for a in VIOLATION_ANCHORS]
            self._available = True
            logger.info(f"FlagModel loaded. {len(VIOLATION_ANCHORS)} violation anchors embedded.")

        except ImportError:
            logger.warning(
                "sentence-transformers not installed. FlagModel layer is disabled. "
                "Run: pip install sentence-transformers  to enable semantic detection."
            )
        except Exception as e:
            logger.error(f"FlagModel failed to load: {e}. Semantic layer disabled.")

    def analyze_segment(
        self,
        text: str,
        timestamp_start: float = 0.0,
        timestamp_end: float = 0.0,
    ) -> Optional[RiskFlag]:
        """
        Analyse a text segment for semantic similarity to known violation patterns.

        Returns None if:
        - model is not available
        - no anchor phrase exceeds the similarity threshold
        - the text is too short to be meaningful (< 8 words)
        """
        if not self._available or not self._model:
            return None

        words = text.split()
        if len(words) < 8:
            return None  # Too short to be meaningful

        try:
            segment_embedding = self._model.encode(text, convert_to_tensor=True, show_progress_bar=False)
            similarities = self._util.cos_sim(segment_embedding, self._anchor_embeddings)[0]

            # Find the most similar anchor
            best_score_idx = int(self._np.argmax(similarities.cpu().numpy()))
            best_score = float(similarities[best_score_idx])

            if best_score < self.threshold:
                return None

            regulation_id, severity_weight = self._anchor_meta[best_score_idx]
            regulation = REGULATORY_MAP.get(regulation_id)

            if not regulation:
                return None

            # Scale confidence: similarity * severity_weight
            confidence = round(min(best_score * severity_weight, 1.0), 3)

            logger.info(
                f"FlagModel: '{regulation.category.value}' detected "
                f"(similarity={best_score:.3f}, confidence={confidence:.3f})"
            )

            return RiskFlag(
                category=regulation.category.value,
                confidence=confidence,
                transcript_excerpt=text[:600],
                timestamp_start=timestamp_start,
                timestamp_end=timestamp_end,
                regulation_reference=regulation.article,
                explanation=(
                    f"Semantic similarity {best_score:.1%} to known violation pattern. "
                    f"{regulation.description[:200]}"
                ),
                source="ML",
                metadata=self.feature_extractor.extract_segment_features(text, timestamp_end - timestamp_start),
            )

        except Exception as e:
            logger.error(f"FlagModel analysis error: {e}")
            return None

    def analyze_transcript(self, transcript) -> List[RiskFlag]:
        """
        Run semantic analysis over all Agent segments in a transcript.
        Designed to be called from RiskAnalyzer alongside Rules and LLM layers.
        """
        if not self._available:
            return []

        flags = []
        for segment in transcript.segments:
            if segment.speaker != "Agent":
                continue
            flag = self.analyze_segment(segment.text, segment.start, segment.end)
            if flag:
                flags.append(flag)

        logger.info(f"FlagModel found {len(flags)} flags from semantic analysis.")
        return flags

    @property
    def is_available(self) -> bool:
        """Returns True if the model loaded successfully and is ready to use."""
        return self._available
