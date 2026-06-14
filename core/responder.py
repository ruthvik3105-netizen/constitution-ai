"""
responder.py — Query expansion + grounded answer generation via Groq
--------------------------------------------------------------------
Two-stage pipeline:

  Stage 1 — Query Expansion
      The user's conversational query is rewritten by the LLM into
      legal terminology so the retriever finds the right articles.
      e.g. "police barged into my house" →
           "search seizure police entry premises Article 19 freedom
            residence protection against unlawful search warrant"

  Stage 2 — Grounded Answer Generation
      The expanded query is passed to the retriever. The retrieved
      chunks are injected into a strict prompt that instructs the LLM
      to answer ONLY from the provided text, and to cite every claim.

Usage (standalone test):
    python core/responder.py

Depends on:
    GROQ_API_KEY in .env
    core/retriever.py (must be importable)
    data/vectorstore/ (must exist — run embedder.py first)
"""

import os
from dotenv import load_dotenv
from groq import Groq

from retriever import retrieve

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL  = "llama-3.3-70b-versatile"

# Number of chunks to retrieve after query expansion.
# 5 is the default; expansion improves precision so we don't need more.
DEFAULT_K = 5

# ── Stage 1: Query Expansion ───────────────────────────────────────────────────

EXPANSION_SYSTEM_PROMPT = """You are a legal search assistant specialising in Indian constitutional law.

Your job is to rewrite a citizen's query into a concise list of legal search terms
that will help retrieve the most relevant articles from the Indian Constitution.

Rules:
- Output ONLY the expanded search terms, nothing else
- No preamble, no explanation, no bullet points
- Include relevant Article numbers if you know them
- Include legal terminology that would appear in constitutional text
- Keep it under 40 words
- Do not answer the question — only expand the search terms"""

def expand_query(query: str) -> str:
    """
    Rewrite a conversational query into legal search terms.
    Falls back to the original query if the API call fails.
    """
    try:
        response = client.chat.completions.create(
            model    = MODEL,
            messages = [
                {"role": "system", "content": EXPANSION_SYSTEM_PROMPT},
                {"role": "user",   "content": query},
            ],
            max_tokens  = 80,       # expansion should be short
            temperature = 0.0,      # deterministic — we want consistent expansion
        )
        expanded = response.choices[0].message.content.strip()
        return expanded
    except Exception as e:
        print(f"[Query expansion failed: {e}] — using original query")
        return query


# ── Stage 2: Grounded Answer Generation ───────────────────────────────────────

ANSWER_SYSTEM_PROMPT = """You are a legal aid assistant that helps Indian citizens understand their constitutional rights.

You will be given:
1. A citizen's question or situation
2. Relevant articles from the Indian Constitution

Your job is to provide a clear, structured answer using ONLY the provided articles.

Format your response in exactly this structure:

## Summary
One or two sentences directly answering the question in plain language.

## Your Rights
List the specific rights or protections that apply, in plain language.
Cite each right as: (Article <number> — <title>)

## What You Can Do
Concrete steps the person can take, grounded in the law.
Cite each step with the relevant Article.

## Legal Basis
List each article used, with a one-line plain-language summary of what it says.

Rules you must follow:
- ONLY use information from the provided articles. Do not add knowledge from outside.
- If the provided articles are not relevant to the question, say so honestly.
- Never fabricate article numbers or content.
- Use plain language — the user is not a lawyer.
- End with: "⚠ This is legal information, not legal advice. For serious matters, consult a lawyer or legal aid organisation."
"""

def format_chunks_as_context(chunks: list[dict]) -> str:
    """
    Format retrieved chunks into a readable context block for the LLM prompt.
    """
    lines = ["RELEVANT ARTICLES FROM THE INDIAN CONSTITUTION:\n"]
    for c in chunks:
        lines.append(f"--- Article {c['article_number']}: {c['title']} (Part {c['part_number']} — {c['part_name']}) ---")
        lines.append(c["text"])
        lines.append("")
    return "\n".join(lines)


def respond(query: str, k: int = DEFAULT_K) -> dict:
    """
    Full pipeline: expand query → retrieve → generate grounded answer.

    Args:
        query : The user's question or situation description
        k     : Number of chunks to retrieve (default: DEFAULT_K)

    Returns:
        dict with keys:
            original_query  — what the user typed
            expanded_query  — the legal search terms used for retrieval
            retrieved       — list of chunk dicts from retriever
            answer          — the LLM's grounded answer string
    """
    # Stage 1: expand
    expanded = expand_query(query)
    print(f"[Expanded query]: {expanded}")

    # Stage 2: retrieve using expanded query
    chunks = retrieve(expanded, k=k)

    # Stage 3: build prompt and generate answer
    context  = format_chunks_as_context(chunks)
    user_msg = f"Citizen's question: {query}\n\n{context}"

    response = client.chat.completions.create(
        model    = MODEL,
        messages = [
            {"role": "system", "content": ANSWER_SYSTEM_PROMPT},
            {"role": "user",   "content": user_msg},
        ],
        max_tokens  = 1024,
        temperature = 0.2,   # low but not zero — allows natural language variation
    )

    answer = response.choices[0].message.content.strip()

    return {
        "original_query" : query,
        "expanded_query" : expanded,
        "retrieved"      : chunks,
        "answer"         : answer,
    }


# ── Standalone test ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_queries = [
        "I was denied admission to a government college because of my caste.",
        "My employer has not paid my wages for two months.",
        "Police entered my house without a warrant and took my belongings.",
    ]

    for query in test_queries:
        print("\n" + "=" * 70)
        print(f"QUERY: {query}")
        print("=" * 70)

        result = respond(query, k=5)

        print(f"\nExpanded : {result['expanded_query']}")
        print(f"\nRetrieved articles:")
        for r in result["retrieved"]:
            print(f"  Art {r['article_number']:>6}  dist={r['distance']}  {r['title']}")

        print(f"\nAnswer:\n{result['answer']}")
        print()