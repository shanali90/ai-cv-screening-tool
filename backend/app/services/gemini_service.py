"""Gemini AI screening service using google-genai SDK.

Features:
- Structured JSON output validated against Pydantic schema
- Concurrency limiter (Semaphore = 2) for bulk processing
- Exponential backoff retry on 429 and 5xx errors
- Automatic fallback from GEMINI_MODEL to GEMINI_FALLBACK_MODEL on 404, 503, or persistent 429s
- One-shot schema repair retry on JSON validation error
- Connection test probe for UI header and pre-demo verification
"""

import asyncio
import json
import logging
import random
import time
from typing import Any, Dict, Optional, Tuple

from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import ValidationError

from app.config import get_settings
from app.services.prompt import (
    SYSTEM_INSTRUCTION,
    GeminiScreeningOutput,
    build_scoring_prompt,
)

logger = logging.getLogger(__name__)

# Concurrency limiter to protect free-tier rate limits during bulk uploads
_SEMAPHORE = asyncio.Semaphore(2)


class GeminiServiceError(Exception):
    """Base exception for Gemini screening errors."""
    pass


class GeminiAuthError(GeminiServiceError):
    """Raised when API key is missing or invalid."""
    pass


class GeminiQuotaError(GeminiServiceError):
    """Raised when API rate limit or daily quota is exceeded."""
    pass


class GeminiModelNotFoundError(GeminiServiceError):
    """Raised when the specified Gemini model is unavailable."""
    pass


class GeminiOverloadedError(GeminiServiceError):
    """Raised when the Gemini model server is overloaded (503)."""
    pass


class GeminiNetworkError(GeminiServiceError):
    """Raised when network connectivity fails."""
    pass


class GeminiSchemaError(GeminiServiceError):
    """Raised when model output repeatedly fails JSON schema validation."""
    pass


def _get_client() -> genai.Client:
    """Create a google-genai Client using configured API key."""
    settings = get_settings()
    key = settings.GEMINI_API_KEY.strip()
    if not key or key == "your-gemini-api-key-here":
        raise GeminiAuthError(
            "GEMINI_API_KEY is not configured. Please set a valid key in .env"
        )
    return genai.Client(api_key=key)


def _classify_api_error(error: Exception) -> Exception:
    """Classify API exception into domain-specific error."""
    err_str = str(error).lower()
    if isinstance(error, APIError):
        code = getattr(error, "code", None)
        if code in (400, 401, 403) or "api_key_invalid" in err_str or "api key" in err_str:
            return GeminiAuthError(f"Gemini API authentication failed: {error}")
        if code == 404 or "not found" in err_str:
            return GeminiModelNotFoundError(f"Model not found: {error}")
        if code == 429 or "quota" in err_str or "resource_exhausted" in err_str:
            return GeminiQuotaError(f"Gemini quota or rate limit exceeded: {error}")
        if code in (500, 502, 503, 504) or "overloaded" in err_str:
            return GeminiOverloadedError(f"Gemini service unavailable/overloaded: {error}")

    if "api key" in err_str or "permission" in err_str:
        return GeminiAuthError(f"Gemini authentication error: {error}")
    if "quota" in err_str or "exhausted" in err_str:
        return GeminiQuotaError(f"Gemini quota exceeded: {error}")
    if (
        "connection" in err_str
        or "timeout" in err_str
        or "network" in err_str
        or "disconnect" in err_str
        or "closed" in err_str
        or "socket" in err_str
        or "reset" in err_str
    ):
        return GeminiNetworkError(f"Network/connection error connecting to Gemini: {error}")

    return GeminiServiceError(f"Gemini error: {error}")


def _invoke_gemini_sync(
    client: genai.Client,
    model_name: str,
    contents: str,
    system_instruction: str = SYSTEM_INSTRUCTION,
) -> str:
    """Execute synchronous generate_content call with JSON response type and optimized thinking latency."""
    thinking_config = None
    if hasattr(types, "ThinkingConfig"):
        try:
            thinking_config = types.ThinkingConfig(thinking_level="MINIMAL")
        except Exception:
            try:
                thinking_config = types.ThinkingConfig(thinking_budget=0)
            except Exception:
                thinking_config = None

    config = types.GenerateContentConfig(
        temperature=0.0,
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=GeminiScreeningOutput,
        thinking_config=thinking_config,
    )
    response = client.models.generate_content(
        model=model_name,
        contents=contents,
        config=config,
    )
    if not response.text:
        raise GeminiServiceError("Empty response received from Gemini model")
    return response.text.strip()


async def _execute_with_retry(
    client: genai.Client,
    model_name: str,
    contents: str,
    system_instruction: str = SYSTEM_INSTRUCTION,
    max_retries: int = 3,
) -> str:
    """Execute model call in threadpool with exponential backoff on 429/5xx."""
    last_exc: Optional[Exception] = None

    for attempt in range(max_retries):
        try:
            # Run blocking SDK call inside threadpool executor
            raw_text = await asyncio.to_thread(
                _invoke_gemini_sync,
                client,
                model_name,
                contents,
                system_instruction,
            )
            return raw_text
        except Exception as e:
            classified = _classify_api_error(e)
            last_exc = classified

            # Immediate fail if bad auth, model not found, or daily limit exhausted (fall back immediately)
            err_msg_lower = str(e).lower()
            if isinstance(classified, (GeminiAuthError, GeminiModelNotFoundError)) or "per day limit exceeded" in err_msg_lower or "daily" in err_msg_lower:
                raise classified

            # Retry on rate limit (429), overloaded (503), network disconnects, or unexpected API errors
            if attempt < max_retries - 1:
                backoff = (2 ** attempt) + random.uniform(0.5, 1.2)
                logger.warning(
                    f"Attempt {attempt + 1} for {model_name} failed: {classified}. Retrying in {backoff:.1f}s..."
                )
                await asyncio.sleep(backoff)
                continue

            raise classified

    if last_exc:
        raise last_exc
    raise GeminiServiceError(f"Failed to generate content with {model_name}")


async def score_candidate(
    cv_text: str,
    job_title: str,
    job_description: str,
    required_skills: list[str],
    required_experience_years: int,
) -> Tuple[Dict[str, Any], str]:
    """Score a candidate CV against job requirements using Gemini with automatic fallback.

    Returns
    -------
    Tuple[Dict[str, Any], str]
        (result_json, model_name_used)
    """
    settings = get_settings()
    client = _get_client()

    primary_model = settings.GEMINI_MODEL
    fallback_model = settings.GEMINI_FALLBACK_MODEL

    prompt = build_scoring_prompt(
        cv_text=cv_text,
        job_title=job_title,
        job_description=job_description,
        required_skills=required_skills,
        required_experience_years=required_experience_years,
    )

    async with _SEMAPHORE:
        selected_model = primary_model
        raw_json_str = ""

        # 1. Attempt with primary model
        try:
            logger.info("Screening CV with primary model '%s' for job '%s' (call 1 of 1)", primary_model, job_title)
            raw_json_str = await _execute_with_retry(
                client=client,
                model_name=primary_model,
                contents=prompt,
                max_retries=3,
            )
        except GeminiAuthError:
            raise
        except Exception as primary_err:
            logger.warning(
                f"Primary model '{primary_model}' encountered {primary_err}. Falling back to '{fallback_model}'..."
            )
            # 2. Fallback attempt
            selected_model = fallback_model
            try:
                logger.info("Retrying screening with fallback model '%s' for job '%s' (call 2 of 2)", fallback_model, job_title)
                raw_json_str = await _execute_with_retry(
                    client=client,
                    model_name=fallback_model,
                    contents=prompt,
                    max_retries=2,
                )
            except Exception as fb_err:
                logger.error(f"Fallback model '{fallback_model}' also failed: {fb_err}")
                primary_str = str(primary_err).lower()
                fb_str = str(fb_err).lower()
                is_quota = (
                    "429" in primary_str
                    or "quota" in primary_str
                    or "resource_exhausted" in primary_str
                    or isinstance(primary_err, GeminiQuotaError)
                ) and (
                    "429" in fb_str
                    or "quota" in fb_str
                    or "resource_exhausted" in fb_str
                    or isinstance(fb_err, GeminiQuotaError)
                )
                if is_quota or isinstance(fb_err, GeminiQuotaError) or "429" in fb_str or "quota" in fb_str:
                    raise GeminiQuotaError("AI daily limit reached, try again later or use Retry") from fb_err
                raise fb_err

        # 3. Parse and validate against Pydantic schema
        try:
            parsed_dict = json.loads(raw_json_str)
            validated = GeminiScreeningOutput.model_validate(parsed_dict)
            result = validated.model_dump()
            result["model_used"] = selected_model
            return result, selected_model
        except (json.JSONDecodeError, ValidationError) as parse_err:
            logger.warning(
                f"Model {selected_model} response failed schema validation: {parse_err}. Initiating repair retry..."
            )
            # 4. Repair attempt: Send error back with repair prompt
            repair_prompt = f"""Your previous response was malformed or failed validation.
Error details: {parse_err}

Please re-evaluate the CV and provide valid, clean JSON strictly adhering to the schema.
Original inputs:
{prompt}
"""
            try:
                repair_raw = await _execute_with_retry(
                    client=client,
                    model_name=selected_model,
                    contents=repair_prompt,
                    max_retries=1,
                )
                repaired_dict = json.loads(repair_raw)
                validated = GeminiScreeningOutput.model_validate(repaired_dict)
                result = validated.model_dump()
                result["model_used"] = selected_model
                result["repaired"] = True
                return result, selected_model
            except Exception as final_err:
                raise GeminiSchemaError(
                    f"Candidate evaluation output could not be validated into required schema: {final_err}"
                )


async def test_gemini_connection() -> Dict[str, Any]:
    """Perform a lightweight test call to verify API key and model connectivity."""
    settings = get_settings()
    client = _get_client()

    primary_model = settings.GEMINI_MODEL
    fallback_model = settings.GEMINI_FALLBACK_MODEL

    start_time = time.perf_counter()
    active_model = primary_model

    try:
        # Lightweight probe call
        config = types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
        )
        resp = await asyncio.to_thread(
            client.models.generate_content,
            model=primary_model,
            contents='Respond strictly with JSON: {"ok": true}',
            config=config,
        )
        latency = round((time.perf_counter() - start_time) * 1000, 1)
        return {
            "status": "connected",
            "model": primary_model,
            "fallback_model": fallback_model,
            "active_model": active_model,
            "latency_ms": latency,
            "response": resp.text.strip(),
        }
    except Exception as primary_err:
        logger.warning(f"Primary model test failed: {primary_err}. Testing fallback model '{fallback_model}'...")
        try:
            active_model = fallback_model
            config = types.GenerateContentConfig(
                temperature=0.0,
                response_mime_type="application/json",
            )
            resp = await asyncio.to_thread(
                client.models.generate_content,
                model=fallback_model,
                contents='Respond strictly with JSON: {"ok": true}',
                config=config,
            )
            latency = round((time.perf_counter() - start_time) * 1000, 1)
            return {
                "status": "connected_fallback",
                "model": primary_model,
                "fallback_model": fallback_model,
                "active_model": active_model,
                "latency_ms": latency,
                "response": resp.text.strip(),
                "warning": f"Primary model '{primary_model}' failed ({primary_err}), but fallback succeeded.",
            }
        except Exception as fb_err:
            classified = _classify_api_error(fb_err)
            fb_str = str(fb_err).lower()
            if "429" in fb_str or "quota" in fb_str or "resource_exhausted" in fb_str:
                return {
                    "status": "quota_fallback",
                    "model": primary_model,
                    "fallback_model": fallback_model,
                    "active_model": fallback_model,
                    "error": str(classified),
                    "message": "AI quota reached, using fallback model",
                }
            return {
                "status": "error",
                "model": primary_model,
                "fallback_model": fallback_model,
                "error": str(classified),
                "message": f"AI connection failed: {classified}",
            }


# ── AI Health Cache ─────────────────────────────────────────────────────────

_PROBE_CACHE: Dict[str, Any] = {
    "result": None,
    "cached_at": 0.0,
    "expires_at": 0.0,
    "last_probe_attempt": 0.0,
}

AI_HEALTH_SUCCESS_TTL = 600.0  # 10 minutes cache for successful / fallback probes
AI_HEALTH_FAILURE_TTL = 120.0  # 2 minutes cache for failed probes
AI_HEALTH_RATE_LIMIT_S = 60.0  # At most 1 manual live probe per minute


def reset_ai_health_cache() -> None:
    """Helper to reset AI health probe cache for testing."""
    _PROBE_CACHE["result"] = None
    _PROBE_CACHE["cached_at"] = 0.0
    _PROBE_CACHE["expires_at"] = 0.0
    _PROBE_CACHE["last_probe_attempt"] = 0.0


async def check_ai_health_cached(probe: bool = False) -> Dict[str, Any]:
    """Retrieve AI health status with caching to protect Gemini quota.

    - When probe=False (default, including page loads): Returns cached probe if still valid (< 10 min).
      If no probe has run yet, returns a lightweight configured status without calling Gemini.
    - When probe=True (explicit 'Test AI now' action): Rate limited to at most once per 60s.
      Executes a live probe and updates the cache (10 min on success/quota_fallback, 2 min on error).
    """
    now = time.time()
    settings = get_settings()

    # 1. Passive / page-load status check (never call Gemini)
    if not probe:
        if _PROBE_CACHE["result"] is not None and now < _PROBE_CACHE["expires_at"]:
            cached = dict(_PROBE_CACHE["result"])
            cached["cached"] = True
            return cached

        # No active probe cached yet: return ready status based on local config
        return {
            "status": "ready",
            "model": settings.GEMINI_MODEL,
            "fallback_model": settings.GEMINI_FALLBACK_MODEL,
            "active_model": settings.GEMINI_MODEL,
            "latency_ms": 0.0,
            "cached": True,
            "message": "AI configured. Probe cached or awaiting test.",
        }

    # 2. Manual probe requested: enforce 1 per minute rate limit
    time_since_last = now - _PROBE_CACHE["last_probe_attempt"]
    if time_since_last < AI_HEALTH_RATE_LIMIT_S and _PROBE_CACHE["result"] is not None:
        cached = dict(_PROBE_CACHE["result"])
        cached["cached"] = True
        cached["rate_limited"] = True
        cached["message"] = f"Rate limited: 1 test per minute. Showing cached status ({int(AI_HEALTH_RATE_LIMIT_S - time_since_last)}s remaining)."
        return cached

    _PROBE_CACHE["last_probe_attempt"] = now

    # 3. Perform live Gemini probe call
    try:
        raw_result = await test_gemini_connection()
        result = dict(raw_result)
        status = result.get("status", "connected")

        primary_err_str = str(result.get("warning", "")).lower()
        if "quota" in primary_err_str or "429" in primary_err_str or status in ("connected_fallback", "quota_fallback"):
            result["status"] = "quota_fallback"
            result["message"] = "AI quota reached, using fallback model"
        elif status == "connected":
            result["status"] = "connected"
            result["message"] = f"AI operational: {result.get('active_model')}"

        result["cached"] = False
        _PROBE_CACHE["result"] = result
        _PROBE_CACHE["cached_at"] = now
        _PROBE_CACHE["expires_at"] = now + AI_HEALTH_SUCCESS_TTL
        return result
    except Exception as e:
        err_str = str(e)
        status = "error"
        message = f"AI connection failed: {err_str}"
        if "429" in err_str.lower() or "quota" in err_str.lower() or "resource_exhausted" in err_str.lower():
            status = "quota_fallback"
            message = "AI quota reached, using fallback model"

        fail_result = {
            "status": status,
            "model": settings.GEMINI_MODEL,
            "fallback_model": settings.GEMINI_FALLBACK_MODEL,
            "active_model": settings.GEMINI_FALLBACK_MODEL if status == "quota_fallback" else None,
            "latency_ms": 0.0,
            "error": err_str,
            "message": message,
            "cached": False,
        }
        _PROBE_CACHE["result"] = fail_result
        _PROBE_CACHE["cached_at"] = now
        ttl = AI_HEALTH_SUCCESS_TTL if status == "quota_fallback" else AI_HEALTH_FAILURE_TTL
        _PROBE_CACHE["expires_at"] = now + ttl
        return fail_result


