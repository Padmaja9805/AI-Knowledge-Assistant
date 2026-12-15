# AI Knowledge Assistant

An AI-powered application that helps you interact with your documents using natural language. Upload your documents and ask questions to get relevant answers based on their content.

Instead of manually searching through long documents, you can simply ask a question and get the information you need.

## Features

- **Document Upload:** Upload PDF, DOCX, and TXT files.
- **Private Accounts:** Register or sign in with an email and password. Each account has its own files and search index.
- **Automatic Text Extraction:** Extracts text from uploaded documents.
- **Document Chunking:** Splits large documents into smaller sections for efficient processing.
- **Semantic Search:** Finds relevant information based on the meaning of your question.
- **AI-Powered Answers:** Synthesizes document evidence in original wording, identifies missing evidence, and adds clearly labeled general context when it helps.
- **Multiple Document Support:** Search and retrieve information across uploaded documents.
- **Conversation Context:** Uses recent questions to support follow-up queries.
- **Fallback Answers:** Returns one relevant statement when the AI answer service is unavailable.
- **Document Management:** View, upload, re-index, and delete documents.

## How It Works

The application uses Retrieval-Augmented Generation (RAG) to answer questions from uploaded documents.

1. Upload your documents.
2. The application extracts text and divides it into smaller chunks.
3. FastEmbed converts the chunks into numerical embeddings.
4. FAISS stores the embeddings and retrieves relevant document sections.
5. The retrieved information is sent to the Groq API.
6. The application improves the answer's clarity without exposing retrieved passages in the interface or API response.

Accounts are stored in SQLite with salted password hashes. An expiring signed
access token is required for all document and search endpoints.
Uploads and vector indexes are stored in separate directories for each account;
legacy files in the original shared folders are not exposed to signed-in users.

## Technologies Used

| Component | Technology |
|---|---|
| Frontend | Streamlit |
| Backend | FastAPI |
| Programming Language | Python |
| Embedding Model | FastEmbed (`BAAI/bge-small-en-v1.5`) |
| Vector Search | FAISS |
| AI Answer Generation | Groq API |
| Document Processing | PyPDF, python-docx |
| Configuration | python-dotenv |

## Project Structure

```text
AI-Knowledge-Assistant/
│
├── ai/                 # AI answer generation services
├── backend/            # FastAPI backend
├── config/             # Application settings
├── document_ai/        # Document processing and indexing
├── embeddings/         # Embedding generation
├── frontend/           # Streamlit user interface
├── rag/                # RAG pipeline
├── uploads/             # Per-account uploaded documents
├── utils/               # Utility functions
├── vector_data/         # Per-account FAISS indexes and document chunks
├── storage/             # SQLite account database
│
├── tests/               # Application tests
├── requirements.txt     # Project dependencies
├── render.yaml          # Render deployment configuration
└── README.md
```

## Getting Started

### Prerequisites

Install the following before running the application:

- Python 3.10 or later
- Git
- A Groq API key

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
```

Move into the project directory:

```bash
cd AI-Knowledge-Assistant
```

Replace the repository URL with your actual GitHub repository URL.

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```powershell
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file using the example configuration:

```powershell
Copy-Item .env.example .env
```

Add a Groq API key and a unique JWT signing secret to `.env`. Generate a
signing secret in PowerShell with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Then configure:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
JWT_SECRET_KEY=paste_the_generated_secret_here

RAG_TOP_K=8
RAG_MIN_SCORE=0.12
MAX_TOKENS=2048

API_URL=http://127.0.0.1:8000
```

Get your API key from [Groq Console](https://console.groq.com/).

**Important:** Never share your API key or upload your `.env` file to GitHub.

### 5. Start the Backend

Open the first terminal and run:

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

The backend will run at:

http://127.0.0.1:8000

### 6. Start the Frontend

Open another terminal, activate the virtual environment, and run:

```bash
streamlit run frontend/app.py
```

Open the application in your browser:

http://localhost:8501

Create an account in the app, upload your documents (up to 20 MB each), and
start asking questions. The Documents page can also create a summary, key
points, and review questions from your files.

## Deployment

The project includes a `render.yaml` file for deployment using Render.

The application is configured with two services:

- **Backend:** FastAPI application.
- **Frontend:** Streamlit application.

### Deployment Steps

1. Push your project to GitHub.
2. Log in to [Render](https://render.com/).
3. Create a new Blueprint and connect your GitHub repository.
4. Render reads the `render.yaml` file and creates the configured services.
5. Add `GROQ_API_KEY` and a unique `JWT_SECRET_KEY` (at least 32 characters)
   securely to the backend environment variables.
6. Deploy both services.
7. Open the frontend service URL and start using the application.

The frontend connects to the backend using the backend URL configured in the Render Blueprint.

### Deployment Notes

- Free hosting services may temporarily sleep after inactivity.
- The first request after inactivity may take longer.
- Uploaded documents, FAISS indexes, and the account database are stored locally
  by default and must use persistent storage in production.
- Free hosting storage may be cleared after restarts or redeployments.
- Configure persistent storage for `uploads/`, `vector_data/`, and
  `storage/users.sqlite3` before serving real users. Use HTTPS in production.

## Running Tests

To run the project test suite:

```bash
python -m pytest -v
```

## License

Add your chosen open-source license here if you intend to distribute the project under one.

---

**AI Knowledge Assistant — Making document search and understanding easier with AI.**