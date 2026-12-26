"""
streamlit_app.py — browser entry point for IRIS.

Run from the project root:

    python -m streamlit run streamlit_app.py

then open http://localhost:8501

This file only prepares the environment and hands over to ui/app.py, which
holds the actual Streamlit application (sidebar, pages, chat).
"""

import os
import runpy
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)                      # memory/, logs/ and data/ paths are relative
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Load .env before anything imports ollama (it reads OLLAMA_HOST at import time).
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT, ".env"), override=False)
except ImportError:
    pass

runpy.run_path(os.path.join(ROOT, "ui", "app.py"), run_name="__main__")
