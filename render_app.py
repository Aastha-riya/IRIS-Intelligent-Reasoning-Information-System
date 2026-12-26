
import os
import streamlit as st
from groq import Groq

st.set_page_config(
    page_title="IRIS AI Assistant",
    page_icon="🧠",
    layout="wide"
)

st.title("🧠 IRIS")
st.caption("Intelligent Reasoning Information System")
st.markdown("Your AI-powered personal assistant.")

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    st.error("AI service is not configured. Please add GROQ_API_KEY.")
    st.stop()

client = Groq(api_key=api_key)

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

SYSTEM_PROMPT = """
You are IRIS, an intelligent AI assistant.

Your responsibilities:
- Answer questions clearly and accurately.
- Help with programming and technical concepts.
- Break complex problems into manageable steps.
- Assist with reasoning, planning and learning.
- Be transparent when you do not know something.

Maintain a helpful, professional and conversational tone.
"""

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("IRIS Controls")
    st.write("AI Model:", MODEL)

    if st.button("Clear conversation"):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.caption("IRIS Cloud Edition")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Ask IRIS anything...")

if prompt:
    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("IRIS is thinking..."):
            try:
                response = client.chat.completions.create(
                    model=MODEL,
                    messages=[
                        {
                            "role": "system",
                            "content": SYSTEM_PROMPT
                        },
                        *st.session_state.messages[-12:]
                    ],
                    max_completion_tokens=1200
                )

                answer = response.choices[0].message.content

                if not answer:
                    answer = "I couldn't generate a response. Please try again."

                st.markdown(answer)

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer
                })

            except Exception as error:
                print(f"IRIS API error: {error}")
                st.error(
                    "IRIS couldn't process your request. "
                    "Please check the AI service configuration or try again later."
                )
