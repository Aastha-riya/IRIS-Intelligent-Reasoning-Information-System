"""
ui/utils/theme.py

CSS injection for the IRIS Streamlit UI.
Dark theme with rounded chat bubbles, custom scrollbar, and agent colours.
"""

DARK_CSS = """
<style>
:root { --bg:#0e1117; --panel:#161b22; --line:#2a313c; --text:#e6edf3; --muted:#8b949e; --iris-accent:#1f6feb; }
html, body, [data-testid="stAppViewContainer"] { background:var(--bg); color:var(--text); font-family:'Segoe UI',system-ui,sans-serif; }
[data-testid="stHeader"] { background:transparent; }
.block-container { max-width:980px; padding-top:3rem; }
[data-testid="stSidebar"] { background:var(--panel); border-right:1px solid var(--line); }
[data-testid="stSidebar"] [role="radiogroup"] { gap:2px; }
[data-testid="stSidebar"] [role="radiogroup"] label { width:100%; margin:0; padding:8px 12px; border-radius:8px; }
[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child { display:none; }
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background:#1f2630; }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) { background:#263041; box-shadow:inset 3px 0 0 var(--iris-accent); }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:focus-visible) { outline:2px solid var(--iris-accent); }
[data-testid="stChatMessage"] { background:transparent; border:1px solid var(--line); border-radius:10px; padding:14px 16px; }
[data-testid="stChatInput"] { border:1px solid var(--line); border-radius:10px; }
.stButton > button, .stDownloadButton > button { background:var(--panel); color:var(--text); border:1px solid var(--line); border-radius:8px; font-weight:500; }
.stButton > button:hover, .stDownloadButton > button:hover { border-color:var(--iris-accent); color:var(--text); }
[data-testid="stExpander"], [data-testid="stFileUploader"] section, [data-testid="stMetric"] { background:var(--panel); border:1px solid var(--line); border-radius:10px; }
[data-testid="stMetric"] { padding:12px; }
.decision-badge { display:inline-block; font-size:.72rem; padding:2px 8px; border-radius:6px; font-weight:600; }
.badge-direct { color:#79c0ff; border:1px solid #1f6feb; }
.badge-tool { color:#56d364; border:1px solid #2ea043; }
.badge-plan { color:#e3b341; border:1px solid #bb8009; }
.badge-clarify { color:#d2a8ff; border:1px solid #6e40c9; }
.status-online { color:#56d364; } .status-offline { color:#f85149; } .status-idle { color:var(--muted); }
</style>
"""


def inject_css() -> None:
    """Call this once at the top of every page to apply the IRIS dark theme."""
    import streamlit as st
    from ui.components.loading_indicator import THINKING_CSS
    st.markdown(DARK_CSS + THINKING_CSS, unsafe_allow_html=True)
