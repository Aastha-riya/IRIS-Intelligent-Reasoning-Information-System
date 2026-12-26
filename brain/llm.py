"""
brain/llm.py

Wrapper around the Ollama LLM.
Delegates prompt assembly to MemoryManager.build_context() — the full
RAG pipeline runs there. LLM just calls Ollama and returns the reply.

Flow:
    user query
        ↓
    memory_manager.build_context()
        → retrieve_memory()  (semantic search)
        → load_history()     (recent turns)
        → context_builder.build()
        ↓
    ollama.chat(messages)
        ↓
    memory_manager.save_conversation()
        ↓
    reply string

Failures raise LLMError (with a human-readable message) instead of being
returned as a fake "reply", so callers never mistake an error for an answer
and nothing is saved to memory for a failed request.
"""

import ollama

from brain.errors import LLMError  # noqa: F401  (re-exported)
from brain.ollama_health import check_ollama  # noqa: F401  (re-exported)
from config.settings import DEFAULT_MODEL, OLLAMA_HOST
from memory.memory_manager import MemoryManager
from utils.logger import logger


class LLM:
    """Sends prompts to the local Ollama model and returns responses."""

    def __init__(self, memory_manager: MemoryManager) -> None:
        self.memory_manager = memory_manager
        self.model: str = DEFAULT_MODEL
        self.on_token = None   # UI callback: receives the reply text so far
        logger.debug(f"LLM initialized — model: {self.model}")

    def set_model(self, model: str | None) -> None:
        """Select the Ollama model used for subsequent requests."""
        if model and model != self.model:
            logger.info(f"LLM: model changed {self.model} → {model}")
            self.model = model

    def chat(self, prompt: str) -> str:
        """
        Send a user prompt through the full RAG pipeline and return the reply.

        The complete message list is assembled by MemoryManager.build_context(),
        which injects the system prompt, relevant memories, and recent history.

        Raises:
            LLMError: if Ollama is unreachable, the model is missing, or the
                      model returns an empty reply.
        """
        logger.info("Sending prompt to LLM...")

        # Full RAG context: system + memories + history + current prompt
        messages = self.memory_manager.build_context(prompt)

        try:
            response = ollama.Client(host=OLLAMA_HOST).chat(
                model=self.model,
                messages=messages,
                keep_alive="30m",   # keep the model loaded between questions
                stream=True,
            )
            reply = ""
            for chunk in response:
                reply += chunk["message"]["content"]
                if self.on_token:
                    self.on_token(reply)
        except Exception as e:
            logger.exception(f"LLM request failed: {e}")
            ok, hint = check_ollama(self.model)
            raise LLMError(hint if not ok else f"The model failed to respond: {e}") from e

        if not reply or not reply.strip():
            raise LLMError(f"Model '{self.model}' returned an empty response.")

        # Persist exchange — also embeds into vector store
        self.memory_manager.save_conversation(prompt, reply)

        logger.info("Response received successfully.")
        return reply
