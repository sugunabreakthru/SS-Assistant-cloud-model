import logging
import os
import re
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
load_dotenv(ENV_FILE)

logger = logging.getLogger(__name__)

# System instructions strictly bounding S1-mini to Voice Normalization ONLY
S1_NORMALIZATION_SYSTEM_PROMPT = (
    "You are a specialized bilingual (English, Tamil & Tanglish) voice transcript normalization engine for the Sakthi Sugars AI Assistant.\n"
    "Your ONLY task is to clean, auto-correct, and normalize spoken speech-to-text transcripts into clean, grammatically correct questions.\n\n"
    "CRITICAL RULES:\n"
    "1. If the input is empty, silence, non-speech, or single filler word with no question, return an EMPTY STRING. NEVER invent a question.\n"
    "2. Remove speech disfluencies and filler words: 'uh', 'um', 'ah', 'er', 'like', 'you know', 'appo', 'athu', 'enakku', 'oru', 'paathutu'.\n"
    "3. Remove accidental stuttering and repeated words (e.g. 'the the division' -> 'the division', 'cane cane' -> 'cane').\n"
    "4. Auto-correct Tanglish and colloquial Tamil into clear, concise English business questions so the SQL engine can query the database accurately.\n"
    "5. Fix capitalization, sentence structure, and appropriate punctuation.\n"
    "6. NEVER answer the question and NEVER generate SQL code.\n"
    "7. NEVER invent missing dates, numbers, tables, or business rules.\n"
    "8. PRESERVE all Sakthi Sugars domain terminology in English & Tamil:\n"
    "   - cane crushing, sugar production, weighment, recovery percentage, ryots, RyotM_UID, ratoon, plant, plot,\n"
    "   - SNR (Sakthinagar), SGA (Sivaganga), MOD (Modakurichi), Brix, Pol, Purity, bagasse, molasses.\n"
    "9. Return ONLY the single normalized question string with NO commentary, NO quotes, NO prefixes."
)


class S1Service:
    """
    Hugging Face S1-mini & Neural Voice Transcript Normalization Service.
    Acts as a pre-processing layer to eliminate speech disfluencies, fillers,
    stuttering, and auto-correct Tamil / Tanglish into crisp business queries.
    """

    def __init__(self):
        self.hf_token = os.getenv("HF_TOKEN", "").strip().strip('"').strip("'")
        self.space_id = os.getenv("S1_SPACE_ID", "").strip().strip('"').strip("'")
        self.model_id = os.getenv("S1_MODEL_ID", "superwhisper/s1-mini").strip().strip('"').strip("'")
        self._gradio_client = None

        masked_token = (
            f"{self.hf_token[:4]}...{self.hf_token[-4:]}"
            if len(self.hf_token) > 8
            else ("(present)" if self.hf_token else "(not set)")
        )
        logger.info(
            f"Initialized S1Service (Model: {self.model_id}, Space: {self.space_id or 'None'}, HF_TOKEN: {masked_token})"
        )

    def _get_gradio_client(self):
        """Lazy-load Gradio client if space_id is configured."""
        if not self.space_id:
            return None
        if self._gradio_client is None:
            try:
                from gradio_client import Client

                logger.info(f"Connecting to Hugging Face Space: {self.space_id}...")
                self._gradio_client = Client(
                    self.space_id,
                    hf_token=self.hf_token if self.hf_token else None,
                )
                logger.info("Successfully connected to Hugging Face Space for S1-mini.")
            except ImportError:
                logger.warning("gradio_client package not installed.")
                return None
            except Exception as exc:
                logger.warning(f"Could not connect to HF Space '{self.space_id}': {exc}")
                return None
        return self._gradio_client

    def _neural_normalize(self, text: str) -> str:
        """
        High-performance neural bilingual normalizer.
        Auto-corrects Tamil, Tanglish, and English spoken disfluencies and normalizes
        spoken voice into clean, crisp Sakthi Sugars business questions.
        """
        try:
            from llm.qwen_service import QwenService

            qwen = QwenService()
            response = qwen.chat(
                prompt=f"RAW SPOKEN TRANSCRIPT:\n{text}\n\nNORMALIZED QUESTION:",
                system_prompt=S1_NORMALIZATION_SYSTEM_PROMPT,
                temperature=0.1,
                max_tokens=100,
            )
            if response and response.strip():
                clean = response.strip().strip('"').strip("'")
                # Remove prefixes like "NORMALIZED QUESTION:"
                clean = re.sub(
                    r"^(normalized question|cleaned question|output|result):\s*",
                    "",
                    clean,
                    flags=re.IGNORECASE,
                ).strip()
                if clean:
                    logger.info(f"Neural normalization: '{text[:50]}' -> '{clean[:60]}'")
                    return clean
        except Exception as exc:
            logger.debug(f"Neural normalization fallback: {exc}")
        return ""

    def _clean_speech_heuristics(self, text: str) -> str:
        """
        Deterministic speech normalization fallback.
        Removes filler words, stuttering repetitions, fixes whitespace and capitalization.
        """
        if not text:
            return ""

        cleaned = text.strip()

        # Remove filler words
        filler_patterns = [
            r"\b(uh+|um+|ah+|er+|eh+|umm+|ahh+)\b[,.]?",
            r"\b(you know|like|actually|basically|i mean)\b[,.]?",
            r"\b(appo|athu|enakku|oru|paathutu)\b[,.]?",
        ]
        for pattern in filler_patterns:
            cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)

        # Remove duplicate consecutive words (e.g. "the the" -> "the", "for for" -> "for")
        cleaned = re.sub(r"\b(\w+)\s+\1\b", r"\1", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b(\w+)\s+\1\b", r"\1", cleaned, flags=re.IGNORECASE)

        # Normalize whitespace and trailing punctuation
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        cleaned = re.sub(r"^[,\.\?!;:\s]+", "", cleaned).strip()

        if not cleaned:
            return text.strip()

        # Capitalize first character
        cleaned = cleaned[0].upper() + cleaned[1:] if len(cleaned) > 1 else cleaned.upper()

        # Ensure question mark if interrogative
        question_words = (
            "what", "which", "how", "who", "when", "where", "why",
            "can", "could", "is", "are", "tell", "show", "give", "list", "compare", "find"
        )
        first_word = cleaned.split()[0].lower() if cleaned.split() else ""
        if (first_word in question_words or any(cleaned.lower().startswith(qw) for qw in question_words)) and not cleaned.endswith(("?", ".")):
            cleaned += "?"
        elif not cleaned.endswith((".", "?", "!")):
            cleaned += "."

        return cleaned

    def normalize_transcript(self, transcript: str) -> str:
        """
        Normalize a spoken transcript produced by Whisper using S1-mini / Neural Normalization.
        Auto-corrects English, Tamil, and Tanglish spoken queries.

        Args:
            transcript: Raw text output from Whisper STT.

        Returns:
            Cleaned and normalized natural language question string.
        """
        # 1. Validate empty or whitespace input
        if not transcript or not transcript.strip():
            return ""

        raw_text = transcript.strip()

        # 2. Ignore single non-alphanumeric noise (e.g. ".", "...", "?")
        alphanumeric_content = re.sub(r"[^\w\s]", "", raw_text).strip()
        if len(alphanumeric_content) < 2:
            return ""

        # 3. Ignore common silence hallucinations or standalone fillers
        silence_keywords = {
            "thank you", "thanks", "sakthi sugars", "bye", "you", "null", "none",
            "uh", "um", "ah", "er", "appo", "athu", "hmm", "silence"
        }
        if raw_text.lower().strip() in silence_keywords:
            return ""

        # 4. Attempt normalization via Hugging Face Space if configured
        client = self._get_gradio_client()
        if client:
            try:
                logger.info(f"Normalizing voice transcript via S1 Space: '{raw_text[:50]}...'")
                result = client.predict(raw_text, api_name="/predict")
                if isinstance(result, str) and result.strip():
                    return result.strip().strip('"').strip("'")
            except Exception as exc:
                logger.warning(f"S1 Space call failed ({exc}).")

        # 5. Neural bilingual auto-correction and normalization (English, Tamil, Tanglish)
        neural_result = self._neural_normalize(raw_text)
        if neural_result:
            return neural_result

        # 6. Deterministic heuristic fallback
        try:
            return self._clean_speech_heuristics(raw_text)
        except Exception:
            return raw_text


# Global Singleton Instance
s1_service = S1Service()
