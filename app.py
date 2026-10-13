"""Streamlit app: ask a car owner's manual a question in English, Hindi or Telugu.

    streamlit run app.py
"""
import hashlib
import json
import os

import streamlit as st

from manual_qa.answer import ManualQA, load_settings
from manual_qa.config import ensure_manual
from manual_qa.language import LANGS

st.set_page_config(page_title="Car Manual Assistant", page_icon="🚗", layout="wide")

EXAMPLES = {
    "en": "What tyre pressure should the front tyres have?",
    "hi": "बैटरी डाउन होने पर क्या कार को धक्का देकर स्टार्ट कर सकते हैं?",
    "te": "ఇంజిన్ ఓవర్‌హీట్ అయితే ఏం చేయాలి?",
}


@st.cache_resource(show_spinner="Reading the manual and building the index (first run downloads the models)…")
def load_assistant(pdf_path: str) -> ManualQA:
    s = load_settings()
    return ManualQA(pdf_path, chunk_size=s["chunk_size"], dense_model=s["dense_model"], threshold=s["threshold"])


with st.sidebar:
    st.header("Manual")
    source = st.radio("Which manual?", ["Benchmark: Hyundai Aura (official PDF)", "Upload a PDF (e.g. your Dzire manual)"])
    pdf_path = None
    if source.startswith("Upload"):
        up = st.file_uploader("Owner's manual (PDF)", type="pdf")
        if up:
            data = up.getvalue()
            os.makedirs("data/uploads", exist_ok=True)
            pdf_path = os.path.join("data/uploads", hashlib.sha256(data).hexdigest()[:16] + ".pdf")
            if not os.path.exists(pdf_path):
                open(pdf_path, "wb").write(data)
    else:
        pdf_path = ensure_manual()

    st.header("Options")
    translate = st.checkbox("Translate Hindi/Telugu with NLLB (best accuracy; ~2.5 GB download on first use)",
                            value=True)
    providers = ["None (cited sentences from the manual)"]
    if os.environ.get("GEMINI_API_KEY"):
        providers.append("gemini")
    providers.append("ollama")
    llm = st.selectbox("Write the answer with an LLM", providers)
    llm = None if llm.startswith("None") else llm

tab_ask, tab_bench = st.tabs(["Ask", "Benchmark"])

with tab_ask:
    st.title("Car Manual Assistant")
    st.caption("Finds where the owner's manual answers your question, with page numbers and the best-matching "
               "excerpt. Questions the manual does not cover are declined instead of guessed.")
    cols = st.columns(3)
    for col, (lang, q) in zip(cols, EXAMPLES.items()):
        if col.button(f"{LANGS[lang]} example", use_container_width=True):
            st.session_state["q"] = q
    question = st.text_input("Your question", key="q", placeholder="Ask in English, हिन्दी or తెలుగు")
    if question and pdf_path:
        qa = load_assistant(pdf_path)
        with st.spinner("Searching the manual…"):
            ans = qa.ask(question, translate=translate, llm=llm)
        if ans.abstained:
            st.warning(ans.text)
        else:
            st.markdown("**The manual covers this on:** " + ", ".join(f"page {p}" for p in ans.pages))
            if llm:
                st.success(ans.text)
                st.caption("Written by an LLM from the passages below; check it against them.")
            else:
                st.info(f"**Best-matching excerpt:** {ans.text_en}")
                if ans.lang != "en":
                    st.markdown(f"**{LANGS[ans.lang]} (machine translation):** {ans.text}")
                    st.caption("Machine translation can change the meaning of safety instructions. "
                               "Rely on the English excerpt and the manual page.")
        st.caption(f"Detected language: {LANGS[ans.lang]} · retrieval query: “{ans.query_en}” · "
                   f"confidence {ans.confidence:.3f} (threshold {qa.threshold:.3f})")
        with st.expander("Passages used"):
            for h in ans.passages:
                st.markdown(f"**Page {h.chunk.page}**" + (f" ({h.chunk.label})" if h.chunk.label else "")
                            + (f" · {h.chunk.chapter}" if h.chunk.chapter else ""))
                st.write(h.chunk.text)
    elif question:
        st.info("Upload a manual in the sidebar first.")

with tab_bench:
    st.title("How well does retrieval work?")
    if os.path.exists("reports/retrieval.md"):
        st.markdown(open("reports/retrieval.md", encoding="utf-8").read())
        if os.path.exists("reports/failures.md"):
            with st.expander("Error analysis: questions the system still misses"):
                st.markdown(open("reports/failures.md", encoding="utf-8").read())
    else:
        st.info("Run `python scripts/evaluate.py` to produce the benchmark.")
    if os.path.exists("reports/results.json"):
        with st.expander("Raw results (reports/results.json)"):
            st.json(json.load(open("reports/results.json", encoding="utf-8")))
