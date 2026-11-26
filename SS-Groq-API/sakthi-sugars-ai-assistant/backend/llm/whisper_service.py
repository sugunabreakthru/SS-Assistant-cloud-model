import logging
import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
load_dotenv(ENV_FILE)

logger = logging.getLogger(__name__)

api_key = os.getenv("OPENROUTER_API_KEY")
base_url = os.getenv("OPENROUTER_BASE_URL")

# Sakthi Sugars & Sugar Industry Domain Prompt for Bilingual (English + Tamil + Tanglish) Whisper Accuracy
SUGAR_INDUSTRY_WHISPER_PROMPT = (
    "Sakthi Sugars, cane crushing, sugar production, weighment, recovery percentage, "
    "ryots, RyotM_UID, SNR, SGA, MOD, Sakthinagar, Sivaganga, Modakurichi, "
    "Brix, Pol, Purity, bagasse, molasses, ethanol, distillery, command area, "
    "registered cane, unregistered cane, plot registration, tonnes, quintals, FY 2024-25, FY 2025-26, "
    "சக்தி சுகர்ஸ், கரும்பு அரைவை, சர்க்கரை உற்பத்தி, மீட்பு சதவீதம், எடை விவரம், "
    "விவசாயிகள், உழவர்கள், சக்திநகர், சிவகங்கை, மொடக்குறிச்சி, நடவு, மறுதாம்பு, "
    "கரும்பு பதிவு, karumbu araivai, sugar pathivu, vivasayigal"
)


class WhisperService:
    """
    High-performance bilingual speech-to-text service powered by Whisper-large-v3 on Groq.
    Supports automatic language detection for English, Tamil (தமிழ்), and Tanglish.
    """

    def __init__(self, model_name: str = "whisper-large-v3"):
        self.model = model_name
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
        )

    def transcribe_audio(
        self,
        file_bytes: bytes,
        filename: str = "audio.webm",
        content_type: str = "audio/webm",
        language: str | None = None,
    ) -> dict:
        """
        Transcribe audio bytes using Whisper-large-v3 with domain prompt context.
        """
        try:
            logger.info(f"Transcribing audio ({len(file_bytes)} bytes) using {self.model}...")

            # Prepare tuple for OpenAI/Groq files parameter: (filename, bytes, content_type)
            file_tuple = (filename, file_bytes, content_type)

            kwargs = {
                "file": file_tuple,
                "model": self.model,
                "prompt": SUGAR_INDUSTRY_WHISPER_PROMPT,
                "response_format": "verbose_json",
            }
            if language:
                kwargs["language"] = language

            response = self.client.audio.transcriptions.create(**kwargs)

            text = getattr(response, "text", str(response)).strip()
            detected_lang = getattr(response, "language", "en")
            duration = getattr(response, "duration", None)

            # Filter out known Whisper silence hallucinations and background noise
            silence_hallucinations = {
                "thank you.", "thank you", "thanks for watching.", "thanks for watching",
                "subtitles by", "you", ".", "...", "bye", "silence", "sakthi sugars",
                "sakthi sugars.", "amara", "audio", "video"
            }
            if text.lower().strip() in silence_hallucinations or len(text.strip()) < 2:
                logger.info(f"Filtered silent audio / Whisper hallucination: '{text}'")
                text = ""

            logger.info(f"Whisper-large-v3 transcription result: '{text[:80]}'")

            return {
                "success": True,
                "text": text,
                "model": self.model,
                "language": detected_lang,
                "duration": duration,
            }

        except Exception as exc:
            logger.error(f"Whisper transcription failed: {exc}", exc_info=True)
            # Try fallback to whisper-large-v3-turbo if model was whisper-large-v3
            if self.model == "whisper-large-v3":
                try:
                    logger.info("Retrying transcription with whisper-large-v3-turbo...")
                    file_tuple = (filename, file_bytes, content_type)
                    fallback_resp = self.client.audio.transcriptions.create(
                        file=file_tuple,
                        model="whisper-large-v3-turbo",
                        prompt=SUGAR_INDUSTRY_WHISPER_PROMPT,
                    )
                    text = getattr(fallback_resp, "text", str(fallback_resp)).strip()
                    return {
                        "success": True,
                        "text": text,
                        "model": "whisper-large-v3-turbo",
                    }
                except Exception as fallback_exc:
                    logger.error(f"Fallback whisper transcription failed: {fallback_exc}")

            return {
                "success": False,
                "error": str(exc),
                "text": "",
            }


whisper_service = WhisperService()
