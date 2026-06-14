# ConstitutionAI — Citizen Legal Rights Assistant

A RAG-based system that answers Indian citizens' legal queries in plain language,
grounded in the Indian Constitution with verifiable article citations.

## Stack
Python · ChromaDB · Sentence Transformers · Groq (Llama 3.3 70B) · Streamlit

## Setup
All scripts must be run from the project root.

1. Create and activate a virtual environment
   python -m venv venv
   venv\Scripts\activate

2. Install dependencies
   pip install -r requirements.txt

3. Add your Groq API key to a .env file
   GROQ_API_KEY=your_key_here

4. Build the vector store
   python core/embedder.py

5. Run the app
   streamlit run app.py