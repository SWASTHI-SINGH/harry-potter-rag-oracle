<div align="center">

# ⚡ Alohomora · Harry Potter RAG Oracle

### Ask questions about the wizarding world and get grounded answers from the books, with sources.

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![Gemini](https://img.shields.io/badge/Google-Gemini-4285F4?style=for-the-badge&logo=google&logoColor=white)
![Sentence Transformers](https://img.shields.io/badge/Sentence--Transformers-mpnet-C9A84C?style=for-the-badge)
![RAG](https://img.shields.io/badge/Pipeline-RAG-8B0000?style=for-the-badge)

![Oracle interface](assets/ui_oracle.png)

</div>

---

## 🧙 What is this?

**Harry Potter RAG Oracle** is an end-to-end retrieval-augmented generation (RAG) app built around the seven Harry Potter novels. You ask a question in plain English. The app finds the most relevant passages in the books, re-ranks them, and asks **Google Gemini** to write a short answer using *only* those passages. The book and page of every passage used are shown next to the answer.

> *Example:* **"Who gave Harry the Invisibility Cloak?"** → a short, flowing answer, plus source chips such as `HP1: Sorcerer's Stone · p.259`.

The retrieval pipeline is written by hand, with no LangChain or similar framework, so each step is easy to read and explain.

## ✨ Features

| | Feature | Details |
|---|---|---|
| 🔍 | **Two-stage retrieval** | Semantic search finds 40 candidates, and a cross-encoder re-ranks them to the best 5. |
| 📚 | **Book filter** | Search all seven books or restrict a question to a single one. |
| 🧾 | **Source chips** | Every answer shows the book, page and rerank score of the passages it used. |
| 🛡️ | **Grounded answers** | The model may only use the retrieved passages, and it says so when they aren't enough. |
| 🎨 | **Themed interface** | A dark, parchment-and-gold Streamlit UI with Oracle, Architecture and About tabs. |
| 💡 | **Suggested questions** | One-click example questions in the sidebar. |
| 🪄 | **Preview mode** | With no key or index, the app runs with clearly labelled sample answers. No fake citations. |

## 🖼️ Screenshots

| Pipeline Architecture | About This Project |
|---|---|
| ![Pipeline](assets/ui_pipeline.png) | ![About](assets/ui_about.png) |

## 🏗️ How it works

```mermaid
flowchart LR
    A["📄 Book PDFs<br/>PyMuPDF"] --> B["✂️ Chunker<br/>1200 chars / 200 overlap"]
    B --> C["🧠 Embeddings<br/>all-mpnet-base-v2 · 768-d"]
    C --> D[("🗄️ Vector store<br/>NumPy .npz")]
    Q["❓ Your question"] --> E["🔍 Retriever<br/>top-40 by cosine similarity"]
    D --> E
    E --> F["⚖️ Cross-encoder<br/>ms-marco-MiniLM → top-5"]
    F --> G["🤖 Gemini<br/>grounded answer"]
    G --> H["⚡ Answer + book/page sources"]
```

1. **Ingest:** the notebook extracts text from each book PDF page by page (keeping book and page metadata) and splits it into overlapping 1,200-character chunks. The corpus ends up as **7,079 chunks**.
2. **Embed and store:** each chunk is embedded with `all-mpnet-base-v2` (768 dimensions) and saved to a local NumPy `.npz` store that supports exact cosine search.
3. **Retrieve:** your question is embedded the same way, and the 40 most similar chunks are fetched (optionally within one book).
4. **Re-rank:** a cross-encoder (`ms-marco-MiniLM-L-6-v2`) scores each question-passage pair and keeps the best 5.
5. **Generate:** Gemini receives those 5 passages and a strict prompt: answer only from the passages, in short flowing prose, with no invented facts.

## 🧰 Tech stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| UI | Streamlit |
| PDF parsing | PyMuPDF |
| Embeddings | `sentence-transformers` · `all-mpnet-base-v2` |
| Vector store | NumPy `.npz`, exact cosine similarity |
| Re-ranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| LLM | Google Gemini via the `google-genai` SDK (default `gemini-3.5-flash-lite`) |

## 🚀 Quick start

### Option A: Preview mode (2 minutes, no key needed)

Runs the UI with a few built-in sample answers. It downloads no models and needs no books.

```bash
git clone https://github.com/YOUR-USERNAME/harry-potter-rag-oracle.git
cd harry-potter-rag-oracle
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

### Option B: Full RAG (live answers)

1. **Install the full dependencies**
   ```bash
   python -m pip install -r requirements-rag.txt
   ```
2. **Add your books.** Put your own legally obtained PDFs in `pdf/` (the filenames are listed in the notebook's Step 2). The books are **not** included in this repository.
3. **Build the index.** Run `harry_potter_rag_v3.ipynb` top to bottom. It creates `data/chunks.pkl`, `data/vector_store/numpy_store.npz` and downloads the embedding model into `models/`. The first run takes about 10-15 minutes.
4. **Add your Gemini key.** Copy `env.example` to `.env` and set your key from [Google AI Studio](https://aistudio.google.com/apikey):
   ```env
   GEMINI_API_KEY=your_key_here
   ```
5. **Run the app**
   ```bash
   python -m streamlit run app.py
   ```

The sidebar shows **✅ Live RAG Backend Connected** when everything is found. Otherwise the app stays in labelled preview mode, and a caption under the banner says what is missing.

> 💡 **Windows tip:** use `python -m streamlit run app.py` rather than `streamlit run app.py`. Some security policies block the `streamlit.exe` launcher.

## ⚙️ Configuration

| Variable | Required | Description |
|---|:---:|---|
| `GEMINI_API_KEY` | ✅ for live mode | Your Google AI Studio key (`GOOGLE_API_KEY` also works). |
| `GEMINI_MODEL` | optional | Override the model, default `gemini-3.5-flash-lite`. |

Never commit your `.env` file. It is already listed in `.gitignore`.

## 💬 Try asking

- *Who gave Harry the Invisibility Cloak?*
- *What are Horcruxes and how did Voldemort create them?*
- *Who is the Half-Blood Prince?* (try it with the **HP6** filter)
- *What is the prophecy about Harry and Voldemort?*
- *How does the Sorting Hat decide which house a student belongs to?*

## 📁 Project structure

```text
├── app.py                      Streamlit interface and preview/live routing
├── rag_core.py                 Retrieval, re-ranking and Gemini generation
├── harry_potter_rag_v3.ipynb   Ingestion, chunking and indexing workflow
├── requirements.txt            Lightweight dependencies (preview mode)
├── requirements-rag.txt        Full dependencies (live mode)
├── env.example                 Environment variable template
├── assets/                     README screenshots
├── pdf/                        Your local book PDFs        (git-ignored)
├── data/                       Chunks and vector store     (git-ignored)
└── models/                     Local embedding model       (git-ignored)
```

## 🧠 Design notes

- **Why two-stage retrieval?** Embedding search is fast but approximate, so the cross-encoder re-scores the top 40 candidates and keeps the 5 that match the question best.
- **Why a NumPy store?** About 7,000 chunks are small enough for exact cosine search in memory. It removes a database dependency and keeps the app easy to run and inspect.
- **Why strict prompting?** The model must stay inside the retrieved passages and admit when they fall short, which reduces made-up details.
- **Why a preview mode?** It lets the UI be hosted for free, without the copyrighted books or a key, while never presenting sample text as real retrieval.

## ⚠️ Limitations

- **Short answers.** Only 5 passages reach the model, so very broad questions ("Tell me everything about Harry") get a summary rather than the full story. Raising `final_k` in `ask()` gives richer answers.
- **Retrieval can miss.** If the right passage isn't among the top 40 candidates, the answer will say the passages are insufficient.
- **Bring your own books.** The novels are copyrighted and are not distributed with this project.
- **Fan project.** This is an unofficial educational project, not affiliated with J.K. Rowling, Warner Bros. or any rights holder.

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| App shows *Portfolio preview* instead of *Live* | Check the sidebar caption: it names the missing key, `data/` index files or import. |
| `ModuleNotFoundError` | Activate the virtual environment and run `python -m pip install -r requirements-rag.txt`. |
| `404 NOT_FOUND` for a Gemini model | Set `GEMINI_MODEL` in `.env` to a model your key can use. |
| `os error 1455` or OpenBLAS memory errors (Windows) | Close other apps and kernels, and increase the Windows page file. |

---

<div align="center">

*"It is our choices, Harry, that show what we truly are, far more than our abilities."*

**Built with 🪄 Python, Streamlit and Gemini**

</div>
