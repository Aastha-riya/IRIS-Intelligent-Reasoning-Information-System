"""
brain/ollama_health.py

Cheap "is Ollama usable?" check. Imports only ollama + settings (no FAISS /
embedding models), so the UI can show Ollama status even when other parts
of the stack are still loading or failed to load.
"""

import ollama

from config.settings import DEFAULT_MODEL, OLLAMA_HOST
from utils.logger import logger


def _model_names(listing) -> list[str]:
    """Extract model names from ollama.list() across client versions."""
    models = listing.get("models", []) if isinstance(listing, dict) else getattr(listing, "models", [])
    names: list[str] = []
    for m in models or []:
        if isinstance(m, dict):
            name = m.get("model") or m.get("name")
        else:
            name = getattr(m, "model", None) or getattr(m, "name", None)
        if name:
            names.append(str(name))
    return names


def check_ollama(model: str | None = None) -> tuple[bool, str]:
    """
    Check that the Ollama server is reachable and the model is installed.

    Returns (ok, message). The message is safe to show directly to the user.
    """
    model = model or DEFAULT_MODEL
    try:
        names = _model_names(ollama.Client(host=OLLAMA_HOST).list())
    except Exception as exc:
        logger.warning(f"Ollama health check failed: {exc}")
        return False, (
            f"Cannot reach Ollama at {OLLAMA_HOST}. Make sure Ollama is installed "
            f"and running (start the Ollama app, or run `ollama serve`)."
        )

    wanted = {model, f"{model}:latest"} if ":" not in model else {model}
    if not any(n in wanted or n.split(":")[0] == model for n in names):
        return False, (
            f"Model '{model}' is not installed in Ollama. "
            f"Run `ollama pull {model}` and try again."
        )
    return True, f"Ollama is running and '{model}' is available."
