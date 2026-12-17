from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from threading import Lock
from typing import Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from app.config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)
_CONNECTION_STATUS_LOCK = Lock()
_CONNECTION_STATUS = {
    "gemini_connection_status": "not_tested",
    "gemini_last_checked_at": None,
    "gemini_connection_message": None,
}


class GeminiUnavailableError(Exception):
    """Raised when Gemini API is not configured or cannot be reached."""


class GeminiClient:
    """
    Wrapper around the official Google GenAI SDK (`google-genai`).
    Never logs or exposes GEMINI_API_KEY.
    """

    def __init__(self) -> None:
        self._settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return self._settings.gemini_configured

    @property
    def model_name(self) -> str:
        return self._settings.GEMINI_MODEL

    def status_summary(self) -> dict:
        with _CONNECTION_STATUS_LOCK:
            connection_status = dict(_CONNECTION_STATUS)
        return {
            "gemini_configured": self.is_configured,
            "gemini_model": self.model_name,
            "env_source": self._settings.env_source,
            **connection_status,
        }

    @staticmethod
    def _record_connection_status(
        status: str, message: str, checked_at: str | None = None
    ) -> None:
        with _CONNECTION_STATUS_LOCK:
            _CONNECTION_STATUS.update(
                {
                    "gemini_connection_status": status,
                    "gemini_last_checked_at": checked_at or datetime.now(timezone.utc).isoformat(),
                    "gemini_connection_message": message,
                }
            )

    def test_connection(self) -> dict:
        checked_at = datetime.now(timezone.utc).isoformat()
        try:
            self.generate_text(
                system_instruction="Connection check only. Return exactly OK.",
                user_prompt="Reply with OK.",
                max_output_tokens=64,
            )
        except GeminiUnavailableError as exc:
            self._record_connection_status("failed", str(exc), checked_at)
            raise

        self._record_connection_status(
            "connected", "Live connection test succeeded.", checked_at
        )
        return {
            "status": "connected",
            "model": self.model_name,
            "checked_at": checked_at,
        }

    def _provider_error(self, exc: Exception, operation: str) -> GeminiUnavailableError:
        status_code = getattr(exc, "code", None)
        if status_code == 404:
            detail = (
                f"Gemini returned HTTP 404 for model '{self.model_name}'. "
                "The model is not found or is unavailable to this API key; verify the model name and access."
            )
        elif status_code in (401, 403):
            detail = (
                f"Gemini authorization failed (HTTP {status_code}). "
                "Check the API key, project access, and API restrictions."
            )
        elif status_code == 429:
            detail = (
                "Gemini quota or rate limit reached (HTTP 429). "
                "Check the project's quota and billing status."
            )
        elif isinstance(status_code, int):
            detail = f"Gemini request failed (HTTP {status_code}). Check model compatibility and provider status."
        else:
            detail = f"Gemini request failed ({type(exc).__name__}). Check network access and backend logs."

        logger.warning(
            "Gemini %s failed (http_status=%s, exception=%s)",
            operation,
            status_code if isinstance(status_code, int) else "unavailable",
            type(exc).__name__,
        )
        return GeminiUnavailableError(detail)

    def generate_structured(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        response_schema: Type[T],
    ) -> T:
        if not self.is_configured:
            raise GeminiUnavailableError(
                "GEMINI_API_KEY is not configured in backend environment."
            )

        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise GeminiUnavailableError(
                "google-genai SDK is not installed."
            ) from exc

        try:
            client = genai.Client(api_key=self._settings.GEMINI_API_KEY)
            response = client.models.generate_content(
                model=self.model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                ),
            )
            self._record_connection_status("connected", "Gemini API request succeeded.")
            raw_text: Optional[str] = getattr(response, "text", None)
            if not raw_text:
                raise GeminiUnavailableError("Gemini returned an empty response.")

            parsed_json = json.loads(raw_text)
            return response_schema.model_validate(parsed_json)

        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("Gemini returned invalid structured payload: %s", type(exc).__name__)
            raise GeminiUnavailableError(
                f"Gemini returned invalid structured JSON: {type(exc).__name__}"
            ) from exc
        except GeminiUnavailableError:
            self._record_connection_status("failed", "Gemini returned an unusable response.")
            raise
        except Exception as exc:
            error = self._provider_error(exc, "structured generation")
            self._record_connection_status("failed", str(error))
            raise error from exc

    def generate_text(
        self,
        *,
        system_instruction: str,
        user_prompt: str,
        max_output_tokens: int | None = None,
    ) -> str:
        if not self.is_configured:
            raise GeminiUnavailableError(
                "GEMINI_API_KEY is not configured in backend environment."
            )
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=self._settings.GEMINI_API_KEY)
            response = client.models.generate_content(
                model=self.model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                    max_output_tokens=max_output_tokens,
                ),
            )
            self._record_connection_status("connected", "Gemini API request succeeded.")
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                raise GeminiUnavailableError("Gemini returned empty text.")
            return text
        except GeminiUnavailableError as exc:
            self._record_connection_status("failed", str(exc))
            raise
        except Exception as exc:
            error = self._provider_error(exc, "text generation")
            self._record_connection_status("failed", str(error))
            raise error from exc
