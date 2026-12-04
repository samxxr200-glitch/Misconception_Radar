"""Thin wrappers over model APIs. Each call returns (parsed_json, usage_dict).

Supported providers:
  anthropic:<model>   e.g. anthropic:claude-opus-5-5, anthropic:claude-haiku-5-5
  gemini:<model>      e.g. gemini:gemini-flash-latest   (free tier available via Google AI Studio)
"""
from __future__ import annotations

import base64
import json
import os
import time

# USD per 1M tokens (input, output). Anthropic prices from Anthropic's published pricing (Nov 2026).
# Gemini prices change often - fill in from ai.google.dev/pricing if you want cost estimates.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}

# Models that support Anthropic's server-side refusal fallback.
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"}


class ModelError(RuntimeError):
    pass


def split_spec(spec: str) -> tuple[str, str]:
    if ":" not in spec:
        raise ValueError(f"Model spec must look like 'provider:model', got {spec!r}")
    provider, model = spec.split(":", 1)
    return provider.strip().lower(), model.strip()


def estimate_cost(model: str, in_tok: int, out_tok: int) -> float | None:
    p = PRICES.get(model)
    if not p:
        return None
    return in_tok / 1e6 * p[0] + out_tok / 1e6 * p[1]


def missing_key(spec: str) -> str | None:
    """Return a friendly message if the API key this model needs isn't set, else None."""
    provider, _ = split_spec(spec)
    if provider == "anthropic" and not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        return ("No Anthropic API key set. Paste one under 'API keys' in the sidebar, "
                "or choose a gemini: model and use a free Gemini key (aistudio.google.com/apikey).")
    if provider == "gemini" and not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        return ("No Gemini API key set. Get a free one at aistudio.google.com/apikey and paste it "
                "under 'API keys' in the sidebar (or put GEMINI_API_KEY in .env).")
    return None


def call_json(spec: str, prompt: str, schema: dict, image_jpeg: bytes | None = None,
              effort: str = "medium") -> tuple[dict, dict]:
    msg = missing_key(spec)
    if msg:
        raise ModelError(msg)
    provider, model = split_spec(spec)
    t0 = time.perf_counter()
    if provider == "anthropic":
        data, in_tok, out_tok = _anthropic(model, prompt, schema, image_jpeg, effort)
    elif provider == "gemini":
        data, in_tok, out_tok = _gemini(model, prompt, schema, image_jpeg, effort)
    else:
        raise ValueError(f"Unknown provider {provider!r}")
    usage = {
        "model": spec,
        "latency_s": round(time.perf_counter() - t0, 2),
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "cost_usd": estimate_cost(model, in_tok, out_tok),
    }
    return data, usage


# --------------------------------------------------------------------------- Anthropic
def _anthropic(model, prompt, schema, image_jpeg, effort):
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    content: list[dict] = []
    if image_jpeg is not None:
        content.append({
            "type": "image",
            "source": {"type": "base64", "media_type": "image/jpeg",
                       "data": base64.standard_b64encode(image_jpeg).decode("ascii")},
        })
    content.append({"type": "text", "text": prompt})
    kwargs = dict(
        model=model,
        max_tokens=16000,
        messages=[{"role": "user", "content": content}],
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    )
    try:
        if model in _FALLBACK_MODELS:
            resp = client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
        else:
            resp = client.messages.create(**kwargs)
    except anthropic.AuthenticationError as e:
        raise ModelError("Anthropic API key missing or invalid (set ANTHROPIC_API_KEY).") from e
    except anthropic.RateLimitError as e:
        raise ModelError("Anthropic rate limit hit - wait a minute and retry.") from e
    except anthropic.APIStatusError as e:
        raise ModelError(f"Anthropic API error {e.status_code}: {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise ModelError("Could not reach the Anthropic API (network).") from e

    if resp.stop_reason == "refusal":
        raise ModelError("Model declined the request.")
    if resp.stop_reason == "max_tokens":
        raise ModelError("Response was cut off (max_tokens).")
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    return _loads(text), resp.usage.input_tokens, resp.usage.output_tokens


# --------------------------------------------------------------------------- Gemini
def _gemini(model, prompt, schema, image_jpeg, effort="medium"):
    from google import genai
    from google.genai import types

    client = genai.Client()  # reads GEMINI_API_KEY or GOOGLE_API_KEY
    parts = []
    if image_jpeg is not None:
        parts.append(types.Part.from_bytes(data=image_jpeg, mime_type="image/jpeg"))
    parts.append(prompt)
    # Transcription doesn't need deep reasoning; default thinking made one sheet take ~4 minutes.
    level = {"low": "low", "medium": "low", "high": "high"}.get(effort, "low")
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=schema,
        thinking_config=types.ThinkingConfig(thinking_level=level),
    )
    resp = None
    for attempt in range(4):  # retry temporary overload / rate-limit errors with backoff
        try:
            resp = client.models.generate_content(model=model, contents=parts, config=config)
            break
        except Exception as e:  # google-genai raises its own APIError subclasses
            code = getattr(e, "code", None)
            if code in (429, 500, 503) and attempt < 3:
                time.sleep([3, 8, 20][attempt])
                continue
            if code == 404:
                raise ModelError(f"Gemini model '{model}' not found for this key. Try gemini-3.5-flash.") from e
            if code in (429, 503):
                raise ModelError(f"Gemini is overloaded or rate-limited ({code}). Wait a minute, "
                                 f"or switch to another Gemini model in the sidebar.") from e
            raise ModelError(f"Gemini API error: {e}") from e
    if not resp.text:
        raise ModelError("Gemini returned no text (possibly blocked by safety filters).")
    um = resp.usage_metadata
    return (_loads(resp.text),
            getattr(um, "prompt_token_count", 0) or 0,
            getattr(um, "candidates_token_count", 0) or 0)


def _loads(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ModelError(f"Model did not return valid JSON: {text[:200]}") from e
