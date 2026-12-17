"""Small environment-only, round-robin text and image inference clients."""

from __future__ import annotations

import os
import time

import requests

TIMEOUT = (10, 90)
_TEXT_MODELS = {
    "groq": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
    "gemini": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    "freellm": os.getenv("FREELLM_MODEL", "openai/gpt-oss-20b"),
    "github": os.getenv("GITHUB_MODELS_MODEL", "gpt-4o"),
}
_TEXT_PROVIDERS = (
    *(
        ("groq", os.getenv(f"GROQ_API_KEY_{index}", ""))
        for index in range(1, 4)
    ),
    *(
        ("gemini", os.getenv(f"GEMINI_API_KEY_{index}", ""))
        for index in range(1, 4)
    ),
    ("freellm", os.getenv("FREELLM_API_KEY", "")),
    *(
        ("github", os.getenv(f"GH_PAT_{index}", ""))
        for index in range(1, 3)
    ),
)
_IMAGE_TOKENS = tuple(os.getenv(f"HF_TOKEN_{index}", "") for index in range(1, 3))


def _available(items: tuple[tuple[str, str], ...]) -> list[tuple[str, str]]:
    return [(provider, key) for provider, key in items if key.strip()]


def _post_chat(provider: str, key: str, messages: list[dict[str, str]]) -> str:
    if provider == "gemini":
        contents = [
            {"role": "user" if item["role"] != "assistant" else "model",
             "parts": [{"text": item["content"]}]}
            for item in messages
        ]
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{_TEXT_MODELS[provider]}:generateContent",
            params={"key": key},
            json={"contents": contents, "generationConfig": {"temperature": 0.7}},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        return response.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

    if provider == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
    elif provider == "freellm":
        url = os.getenv("FREELLM_API_URL", "https://api.freellm.com/v1/chat/completions")
    else:
        url = "https://models.inference.ai.azure.com/chat/completions"
    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": _TEXT_MODELS[provider],
            "messages": messages,
            "temperature": 0.7,
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()


def generate_text(prompt: str, system: str = "You are a helpful content editor.") -> str:
    """Try configured text providers in rotating order; never log credential values."""
    providers = _available(_TEXT_PROVIDERS)
    if not providers:
        raise RuntimeError("No text provider key is configured in the environment.")
    start = int(time.time()) % len(providers)
    failures: list[str] = []
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    for offset in range(len(providers)):
        provider, key = providers[(start + offset) % len(providers)]
        try:
            return _post_chat(provider, key, messages)
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            detail = f" HTTP {status}" if status else f" ({type(exc).__name__})"
            failures.append(f"{provider}{detail}")
    raise RuntimeError("All configured text providers failed: " + ", ".join(failures))


def generate_image(prompt: str, output_path: str) -> str:
    """Download a generated image from the Hugging Face inference endpoint."""
    tokens = [token for token in _IMAGE_TOKENS if token.strip()]
    if not tokens:
        raise RuntimeError("No HF_TOKEN_1 or HF_TOKEN_2 is configured.")
    models = (
        os.getenv("HF_IMAGE_MODEL", "black-forest-labs/FLUX.1-schnell"),
        "stabilityai/stable-diffusion-xl-base-1.0",
    )
    failures: list[str] = []
    for model in models:
        for token in tokens:
            try:
                response = requests.post(
                    f"https://api-inference.huggingface.co/models/{model}",
                    headers={"Authorization": f"Bearer {token}"},
                    json={"inputs": prompt},
                    timeout=(15, 180),
                )
                response.raise_for_status()
                if not response.headers.get("content-type", "").startswith("image/"):
                    raise ValueError("Inference endpoint returned a non-image response.")
                with open(output_path, "wb") as image_file:
                    image_file.write(response.content)
                return output_path
            except (requests.RequestException, OSError, ValueError) as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                detail = f" HTTP {status}" if status else f" ({type(exc).__name__})"
                failures.append(f"{model}{detail}")
    raise RuntimeError("All configured image inference attempts failed: " + ", ".join(failures))


def configured_text_providers() -> tuple[str, ...]:
    """Expose provider names (never credentials) for diagnostics."""
    return tuple(provider for provider, _ in _available(_TEXT_PROVIDERS))
