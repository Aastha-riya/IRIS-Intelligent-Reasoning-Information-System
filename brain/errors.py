"""
brain/errors.py

Lightweight exception types shared by the brain and core layers.
Kept separate from brain/llm.py so importing them does not load Ollama,
FAISS or embedding models.
"""


class LLMError(RuntimeError):
    """Raised when the Ollama model cannot produce a response."""
