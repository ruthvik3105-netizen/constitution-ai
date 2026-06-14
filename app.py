"""
app.py — Streamlit UI for ConstitutionAI
-----------------------------------------
Wires together retriever and responder into a citizen-facing chat interface.

Usage:
    streamlit run app.py
"""

import streamlit as st
import sys
from pathlib import Path

# Make core/ importable when running from project root
sys.path.insert(0, str(Path(__file__).parent / "core"))

from responder import respond

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ConstitutionAI — Know Your Rights",
    page_icon="⚖️",
    layout="centered",
)

# ── Styling ────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Crimson+Pro:wght@400;600;700&family=Inter:wght@400;500;600&display=swap');

/* ── Base ── */
html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
    background-color: #0F1F3D;
    color: #EEF2F7;
}

/* ── Hide Streamlit chrome ── */
#MainMenu, footer, header { visibility: hidden; }
.block-container {
    max-width: 760px;
    padding: 2.5rem 1.5rem 4rem;
}

/* ── Header ── */
.ca-header {
    text-align: center;
    padding: 2rem 0 1rem;
    border-bottom: 1px solid rgba(255,153,51,0.25);
    margin-bottom: 2rem;
}
.ca-header h1 {
    font-family: 'Crimson Pro', Georgia, serif;
    font-size: 2.4rem;
    font-weight: 700;
    color: #FFFFFF;
    letter-spacing: -0.5px;
    margin: 0 0 0.3rem;
}
.ca-header .tagline {
    font-size: 0.95rem;
    color: #8FA8C8;
    margin: 0;
}
.ca-accent {
    color: #FF9933;
}

/* ── Query input area ── */
.stTextArea textarea {
    background-color: #162440 !important;
    border: 1.5px solid #2A3F63 !important;
    border-radius: 8px !important;
    color: #EEF2F7 !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.97rem !important;
    resize: vertical;
}
.stTextArea textarea:focus {
    border-color: #FF9933 !important;
    box-shadow: 0 0 0 2px rgba(255,153,51,0.15) !important;
}
.stTextArea label {
    color: #8FA8C8 !important;
    font-size: 0.85rem !important;
    font-weight: 500 !important;
    letter-spacing: 0.04em !important;
    text-transform: uppercase !important;
}

/* ── Button ── */
.stButton > button {
    background-color: #FF9933 !important;
    color: #0F1F3D !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.95rem !important;
    border: none !important;
    border-radius: 6px !important;
    padding: 0.6rem 2rem !important;
    width: 100% !important;
    transition: background-color 0.15s ease !important;
}
.stButton > button:hover {
    background-color: #e6861f !important;
}

/* ── Answer card ── */
.answer-card {
    background: #FDF6E3;
    border-left: 4px solid #FF9933;
    border-radius: 0 8px 8px 0;
    padding: 1.8rem 2rem;
    margin-top: 1.8rem;
    color: #1A1A1A;
}
.answer-card h2 {
    font-family: 'Crimson Pro', Georgia, serif;
    font-size: 1.35rem;
    font-weight: 600;
    color: #0F1F3D;
    margin: 1.2rem 0 0.4rem;
}
.answer-card h2:first-child {
    margin-top: 0;
}
.answer-card p, .answer-card li {
    font-size: 0.96rem;
    line-height: 1.7;
    color: #2C2C2C;
}
.answer-card ul {
    padding-left: 1.2rem;
    margin: 0.4rem 0 0.8rem;
}
.answer-card li {
    margin-bottom: 0.4rem;
}
.answer-card .disclaimer {
    margin-top: 1.4rem;
    padding-top: 1rem;
    border-top: 1px solid #E0D5C0;
    font-size: 0.85rem;
    color: #666;
    font-style: italic;
}

/* ── Retrieved articles pills ── */
.sources-section {
    margin-top: 1.2rem;
}
.sources-label {
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #8FA8C8;
    margin-bottom: 0.6rem;
}
.pill-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
}
.pill {
    background: #162440;
    border: 1px solid #2A3F63;
    border-radius: 20px;
    padding: 0.25rem 0.75rem;
    font-size: 0.8rem;
    color: #B8D0EE;
    white-space: nowrap;
}
.pill .art-num {
    color: #FF9933;
    font-weight: 600;
}

/* ── Expanded query note ── */
.expansion-note {
    font-size: 0.78rem;
    color: #5A7A9A;
    margin-top: 0.5rem;
    font-style: italic;
}

/* ── Example queries ── */
.examples-label {
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #8FA8C8;
    margin-bottom: 0.6rem;
}
</style>
""", unsafe_allow_html=True)

# ── Header ─────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="ca-header">
    <h1>⚖️ Constitution<span class="ca-accent">AI</span></h1>
    <p class="tagline">Know your rights under the Indian Constitution — in plain language</p>
</div>
""", unsafe_allow_html=True)

# ── Example queries ────────────────────────────────────────────────────────────
EXAMPLES = [
    "Police entered my house without a warrant and took my belongings.",
    "I was denied admission to a government college because of my caste.",
    "My employer has not paid my wages for two months.",
    "Can the government take away my property without compensation?",
    "I want to know my rights if I am arrested.",
]

st.markdown('<div class="examples-label">Try an example</div>', unsafe_allow_html=True)
cols = st.columns(len(EXAMPLES[:3]))
selected_example = None
for i, col in enumerate(cols):
    with col:
        if st.button(f"eg. {i+1}", key=f"ex_{i}", help=EXAMPLES[i]):
            selected_example = EXAMPLES[i]

# ── Query input ────────────────────────────────────────────────────────────────
default_text = selected_example if selected_example else ""
query = st.text_area(
    "DESCRIBE YOUR SITUATION",
    value=default_text,
    placeholder="e.g. I was detained by police for more than 24 hours without being presented before a magistrate.",
    height=110,
    key="query_input",
)

k = st.slider(
    "Number of articles to retrieve",
    min_value=3,
    max_value=10,
    value=5,
    help="How many constitutional articles the system searches before generating an answer. "
         "Higher values cast a wider net but may introduce less relevant articles."
)

ask_clicked = st.button("Ask ConstitutionAI")

# ── Run pipeline ───────────────────────────────────────────────────────────────
if ask_clicked:
    if not query.strip():
        st.warning("Please describe your situation before submitting.")
    else:
        with st.spinner("Searching the Constitution…"):
            try:
                result = respond(query.strip(), k=k)
            except Exception as e:
                st.error(f"Something went wrong: {e}")
                st.stop()

        # ── Retrieved articles pills ───────────────────────────────────────────
        st.markdown('<div class="sources-section">', unsafe_allow_html=True)
        st.markdown('<div class="sources-label">Articles retrieved</div>', unsafe_allow_html=True)

        pills_html = '<div class="pill-row">'
        for r in result["retrieved"]:
            pills_html += (
                f'<span class="pill">'
                f'<span class="art-num">Art. {r["article_number"]}</span>'
                f' — {r["title"][:35]}{"…" if len(r["title"]) > 35 else ""}'
                f'</span>'
            )
        pills_html += '</div>'
        st.markdown(pills_html, unsafe_allow_html=True)

        st.markdown(
            f'<div class="expansion-note">Search terms used: {result["expanded_query"]}</div>',
            unsafe_allow_html=True
        )
        st.markdown('</div>', unsafe_allow_html=True)

        # ── Answer card ────────────────────────────────────────────────────────
        # Split disclaimer from main answer for separate styling
        answer_text = result["answer"]
        disclaimer = ""
        if "⚠" in answer_text:
            parts = answer_text.split("⚠", 1)
            answer_text = parts[0].strip()
            disclaimer = "⚠ " + parts[1].strip()

        # Convert markdown headings and bullets to HTML for the card
        def md_to_html(text):
            lines = text.split("\n")
            html_lines = []
            for line in lines:
                line = line.rstrip()
                if line.startswith("## "):
                    html_lines.append(f"<h2>{line[3:]}</h2>")
                elif line.startswith("* ") or line.startswith("- "):
                    html_lines.append(f"<li>{line[2:]}</li>")
                elif line == "":
                    html_lines.append("<br>")
                else:
                    html_lines.append(f"<p>{line}</p>")
            # Wrap consecutive <li> in <ul>
            result_html = []
            i = 0
            while i < len(html_lines):
                if html_lines[i].startswith("<li>"):
                    result_html.append("<ul>")
                    while i < len(html_lines) and html_lines[i].startswith("<li>"):
                        result_html.append(html_lines[i])
                        i += 1
                    result_html.append("</ul>")
                else:
                    result_html.append(html_lines[i])
                    i += 1
            return "\n".join(result_html)

        answer_html = md_to_html(answer_text)
        disclaimer_html = f'<div class="disclaimer">{disclaimer}</div>' if disclaimer else ""

        st.markdown(
            f'<div class="answer-card">{answer_html}{disclaimer_html}</div>',
            unsafe_allow_html=True
        )