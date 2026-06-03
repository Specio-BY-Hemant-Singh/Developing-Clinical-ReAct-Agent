"""
Dual-provider LLM Interface: NVIDIA (vision) + Groq (text), with auto-fallback.

Architecture:
  - Vision OCR  → NVIDIA Llama 3.2 90B Vision (1 image per call)
  - Text calls  → Groq Llama 3.3 70B (primary, fast)
                → NVIDIA Llama 4 Maverick (fallback if Groq rate-limits)
"""
from __future__ import annotations
import time
import openai
from rich.console import Console
from config import settings

console = Console()

# Stay well under 38 RPM for NVIDIA, and Groq's 30 RPM free-tier limit
_NVIDIA_INTERVAL = 60.0 / 35   # ~1.71 s
_GROQ_INTERVAL   = 60.0 / 28   # ~2.14 s


def _make_nvidia_client() -> openai.OpenAI:
    return openai.OpenAI(
        api_key=settings.nvidia_api_key,
        base_url="https://integrate.api.nvidia.com/v1",
        timeout=60.0,
    )


def _make_groq_client() -> openai.OpenAI:
    return openai.OpenAI(
        api_key=settings.groq_api_key,
        base_url="https://api.groq.com/openai/v1",
        timeout=60.0,
    )


class LLMInterface:
    """
    Provides two public methods:
      - _call_vision(b64_image, prompt)  → NVIDIA vision only
      - generate(prompt, temperature)    → Groq first, fallback NVIDIA text
    """

    # ------------------------------------------------------------------ #
    #  Vision (NVIDIA only)                                               #
    # ------------------------------------------------------------------ #

    def _call_vision(self, b64_image: str, prompt: str) -> str:
        """Send exactly ONE page image to NVIDIA Llama 3.2 90B Vision."""
        client = _make_nvidia_client()
        content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_image}"}},
        ]
        for attempt in range(1, 4):
            try:
                response = client.chat.completions.create(
                    model=settings.nvidia_vision_model,
                    messages=[{"role": "user", "content": content}],
                    temperature=0.0,
                    max_tokens=2048,
                    timeout=45.0,
                )
                time.sleep(_NVIDIA_INTERVAL)
                return response.choices[0].message.content or ""
            except openai.RateLimitError:
                wait = 30 * attempt
                console.print(f"[yellow]NVIDIA rate limit – waiting {wait}s...[/yellow]")
                time.sleep(wait)
            except Exception as e:
                console.print(f"[red]NVIDIA vision error (attempt {attempt}): {e}[/red]")
                time.sleep(5)
        return "[VISION_ERROR]"

    # ------------------------------------------------------------------ #
    #  Text generation (Groq primary → NVIDIA fallback)                  #
    # ------------------------------------------------------------------ #

    def generate(self, prompt: str, temperature: float = settings.llm_temperature) -> str:
        """Text-only generation. Tries NVIDIA first, falls back to Groq."""

        # ── NVIDIA attempt ────────────────────────────────────────────
        for attempt in range(1, 3):
            try:
                client = _make_nvidia_client()
                response = client.chat.completions.create(
                    model=settings.nvidia_text_model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=temperature,
                    max_tokens=4096,
                    stop=["OBSERVATION:", "USER:"],
                    timeout=45.0,
                )
                time.sleep(_NVIDIA_INTERVAL)
                return response.choices[0].message.content or ""
            except openai.RateLimitError:
                wait = 20 * attempt
                console.print(f"[yellow]NVIDIA rate limit – waiting {wait}s, then retrying...[/yellow]")
                time.sleep(wait)
            except Exception as e:
                console.print(f"[yellow]NVIDIA error (attempt {attempt}): {e} – trying next...[/yellow]")
                time.sleep(3)

        # ── Groq text fallback ─────────────────────────────────────────
        console.print("[dim]Falling back to Groq text model...[/dim]")
        for attempt in range(1, 4):
            try:
                client = _make_groq_client()
                response = client.chat.completions.create(
                    model=settings.groq_text_model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=temperature,
                    max_tokens=4096,
                    stop=["OBSERVATION:", "USER:"],
                    timeout=45.0,
                )
                time.sleep(_GROQ_INTERVAL)
                return response.choices[0].message.content or ""
            except openai.RateLimitError:
                wait = 30 * attempt
                console.print(f"[yellow]Groq text rate limit – waiting {wait}s...[/yellow]")
                time.sleep(wait)
            except Exception as e:
                console.print(f"[red]Groq text error (attempt {attempt}): {e}[/red]")
                time.sleep(5)

        return "ERROR: Both NVIDIA and Groq text endpoints failed."
