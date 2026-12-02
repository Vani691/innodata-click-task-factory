"""Provider-agnostic OpenAI-compatible LLM client with JSON extraction and rate-limit retries."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Dict, List

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError, APIError


class LLMClient:
    """Thin wrapper over any OpenAI-compatible endpoint (Groq, OpenRouter, Gemini, etc.)."""

    def __init__(self) -> None:
        load_dotenv()
        self.api_key = os.getenv("LLM_API_KEY", "").strip()
        self.base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").strip()
        self.model = os.getenv("LLM_MODEL", "openai/gpt-oss-120b").strip()

        if not self.api_key or self.api_key == "your_api_key_here":
            raise RuntimeError(
                "Missing LLM_API_KEY in .env. Copy .env.example to .env and add your free Groq or OpenRouter key."
            )

        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_retries: int = 4,
    ) -> Dict[str, Any]:
        """Send a chat completion request and robustly parse a JSON object from the reply."""
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        last_err: Exception | None = None
        for attempt in range(1, max_retries + 1):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=6000, response_format={"type": "json_object"},
                )
                content = resp.choices[0].message.content or ""
                return _extract_json(content)
            except RateLimitError as exc:
                wait = min(15 * attempt, 60)
                print(f"  [LLM] Rate limited (attempt {attempt}/{max_retries}); sleeping {wait}s...")
                time.sleep(wait)
                last_err = exc
            except (APIError, ValueError, json.JSONDecodeError) as exc:
                wait = 4 * attempt
                print(f"  [LLM] Parse/API issue (attempt {attempt}/{max_retries}): {exc}. Retrying in {wait}s...")
                time.sleep(wait)
                last_err = exc

        raise RuntimeError(f"LLM JSON request failed after {max_retries} attempts: {last_err}")


def _extract_json(text: str) -> Dict[str, Any]:
    """Extract the first valid JSON object from raw text or fenced markdown blocks."""
    text = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        return json.loads(fence_match.group(1))

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(text[start : end + 1])

    raise ValueError("No JSON object found in LLM response.")
