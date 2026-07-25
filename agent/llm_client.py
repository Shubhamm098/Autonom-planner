"""
LLM Client Wrapper
------------------
Wraps the Groq SDK with retry logic, exponential backoff, structured JSON
extraction, and fallback prompting. All LLM calls route through this module.
Uses the native AsyncGroq client (Groq SDK 1.x) for proper async execution.
"""
from __future__ import annotations
import asyncio
import json
import re
from typing import Any, Optional

from groq import AsyncGroq, APIStatusError, APIConnectionError, RateLimitError
from rich.console import Console

from config import settings

console = Console()


class LLMClient:
    """
    Groq-backed async LLM client with:
    - Native AsyncGroq (no thread pool overhead)
    - Retry & exponential backoff (up to max_retries)
    - Structured JSON extraction with fallback
    - Temperature control for planning vs. creative tasks
    """

    def __init__(self):
        self.client = AsyncGroq(api_key=settings.groq_api_key)
        self.model = settings.groq_model
        self.max_retries = settings.max_retries

    async def complete(
        self,
        messages: list[dict],
        temperature: float = 0.3,
        max_tokens: int = 4096,
        json_mode: bool = False,
    ) -> str:
        """Send a completion request with retry & backoff."""
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                console.print(
                    f"[dim]  🤖 LLM call attempt {attempt}/{self.max_retries}...[/dim]"
                )
                response = await self.client.chat.completions.create(**kwargs)
                content = response.choices[0].message.content or ""
                return content

            except RateLimitError as e:
                wait = 2 ** attempt
                console.print(f"[yellow]  ⚠ Rate limit hit. Waiting {wait}s...[/yellow]")
                await asyncio.sleep(wait)
                last_error = e

            except APIConnectionError as e:
                wait = 2 ** attempt
                console.print(f"[red]  ✗ Connection error. Waiting {wait}s...[/red]")
                await asyncio.sleep(wait)
                last_error = e

            except APIStatusError as e:
                console.print(f"[red]  ✗ API error {e.status_code}: {e.message}[/red]")
                last_error = e
                if e.status_code in (400, 401, 403):
                    break  # non-retriable
                await asyncio.sleep(2 ** attempt)

            except Exception as e:
                console.print(f"[red]  ✗ Unexpected error: {e}[/red]")
                last_error = e
                await asyncio.sleep(1)

        raise RuntimeError(
            f"LLM call failed after {self.max_retries} attempts. Last error: {last_error}"
        )

    async def complete_json(
        self,
        messages: list[dict],
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> dict:
        """
        Request structured JSON output. Falls back to regex extraction
        if the model doesn't return valid JSON.
        """
        raw = await self.complete(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
        )
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            # Fallback: extract first JSON block from the text
            return self._extract_json_fallback(raw)

    def _extract_json_fallback(self, text: str) -> dict:
        """Extract JSON from markdown code blocks or raw text."""
        # Try ```json ... ``` blocks
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass

        # Try first { ... } in text
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass

        console.print("[red]  ✗ JSON extraction failed, returning empty dict[/red]")
        return {}


# Singleton
llm_client = LLMClient()
