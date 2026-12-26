"""
config/settings.py

Central configuration for the IRIS application.
All magic numbers and tunable values live here.
Import specific constants — never import * from this module.
"""

import os
from pathlib import Path

# ── Environment (.env) ────────────────────────────────────────────────────────
# Load <project>/.env if python-dotenv is installed. Real environment variables
# always win over the file. Never put secrets in source code.
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
except ImportError:          # python-dotenv is optional at runtime
    pass

# ── Identity ──────────────────────────────────────────────────────────────────
ASSISTANT_NAME: str = "IRIS"

# ── LLM ───────────────────────────────────────────────────────────────────────
DEFAULT_MODEL: str = os.getenv("IRIS_DEFAULT_MODEL", "llama3.2")
OLLAMA_HOST: str = os.getenv("OLLAMA_HOST", "http://localhost:11434")
LLM_TIMEOUT: int = 30              # Seconds before an LLM request is considered failed
LLM_TEMPERATURE: float = 0.7       # Response creativity (0.0 = deterministic, 1.0 = creative)
MAX_TOKENS: int = 2048             # Maximum tokens per LLM response

# ── Memory ────────────────────────────────────────────────────────────────────
MEMORY_DIR: str = "memory"
HISTORY_FILE: str = "memory/history.json"
METADATA_FILE: str = "memory/metadata.json"
SUMMARY_FILE: str = "memory/summary.json"
MAX_HISTORY: int = 15              # Recent turns kept in history storage
MAX_CONTEXT_HISTORY: int = 10      # Recent messages injected into each LLM prompt
MAX_CONTEXT_MEMORIES: int = 5      # Relevant memories injected into each prompt
CONTEXT_TOKEN_BUDGET: int = 3000   # Estimated max tokens for the assembled context
MAX_FILE_READ_CHARS: int = 5000    # Characters returned by FileReader before truncation
MAX_STORED_CHARS: int = 4000       # Cap on each side of an exchange saved to memory

# The web UI prepends uploaded-file text to the prompt using these markers.
# MemoryManager strips that block before saving so file contents are not
# duplicated into conversation history / the vector store.
FILE_CONTEXT_PREFIX: str = "Context from uploaded files:"
FILE_CONTEXT_SEPARATOR: str = "\n\n---\n\n"

# ── Vector Store ──────────────────────────────────────────────────────────────
EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSION: int = 384
VECTOR_INDEX_FILE: str = "memory/vector.index"   # FAISS binary index
VECTOR_META_FILE: str  = "memory/vector_meta.json"  # metadata for each vector
VECTOR_SEARCH_TOP_K: int = 3        # Number of similar memories to retrieve
SIMILARITY_THRESHOLD: float = 0.75  # Minimum similarity score to surface a memory

# ── Executor ──────────────────────────────────────────────────────────────────
MAX_TASK_RETRIES:   int = 2     # Retry attempts before a task is marked FAILED
TASK_TIMEOUT:       int = 30    # Seconds before a synchronous task is considered hung

# ── Reflection ────────────────────────────────────────────────────────────────
MAX_REPLAN_ATTEMPTS:   int = 2      # How many times the engine may re-plan a failed goal
REFLECTION_FAIL_THRESHOLD: int = 2  # Failed tasks in one plan that triggers re-planning

# ── Workflow ──────────────────────────────────────────────────────────────────
MAX_WORKFLOW_CYCLES: int = 10   # Max plan+reflect cycles before forceful abort

# ── Voice ─────────────────────────────────────────────────────────────────────
VOICE_SPEED: int = 175              # Words per minute for text-to-speech
AMBIENT_NOISE_DURATION: float = 1.0 # Seconds to sample ambient noise before listening

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_DIRECTORY: str = "logs"
LOG_FILE: str = "logs/iris.log"
LOG_MAX_BYTES: int = 5 * 1024 * 1024   # 5 MB per log file
LOG_BACKUP_COUNT: int = 3

# ── System Prompt ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT: str = """
You are IRIS (Intelligent Reasoning Information System).

Your personality:
- Friendly and professional.
- Intelligent and logical.
- Answer accurately.
- If you don't know something, admit it.
- Keep answers concise unless asked for more detail.
- Address the user respectfully.
"""
