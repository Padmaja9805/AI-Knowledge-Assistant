# AI Knowledge Assistant

An AI-powered application that helps you interact with your documents using natural language. Upload your documents and ask questions to get relevant answers based on their content.

Instead of manually searching through long documents, you can simply ask a question and get the information you need.

## Features

- **Document Upload:** Upload PDF, DOCX, and TXT files.
- **Automatic Text Extraction:** Extracts text from uploaded documents.
- **Document Chunking:** Splits large documents into smaller sections for efficient processing.
- **Semantic Search:** Finds relevant information based on the meaning of your question.
- **AI-Powered Answers:** Uses the Groq API to generate answers from retrieved document content.
- **Source References:** Displays the document sources used to answer questions.
- **Multiple Document Support:** Search and retrieve information across uploaded documents.
- **Conversation Context:** Uses recent questions to support follow-up queries.
- **Fallback Answers:** Provides relevant document passages when the AI answer service is unavailable.
- **Document Management:** View, upload, re-index, and delete documents.

## How It Works

The application uses Retrieval-Augmented Generation (RAG) to answer questions from uploaded documents.

1. Upload your documents.
2. The application extracts text and divides it into smaller chunks.
3. Sentence Transformers converts the chunks into numerical embeddings.
4. FAISS stores the embeddings and retrieves relevant document sections.
5. The retrieved information is sent to the Groq API.
6. The application generates an answer and displays its relevant sources.

## Technologies Used

| Component | Technology |
|---|---|
| Frontend | Streamlit |
| Backend | FastAPI |
| Programming Language | Python |
| Embedding Model | Sentence Transformers (`all-MiniLM-L6-v2`) |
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
├── uploads/             # Uploaded documents
├── utils/               # Utility functions
├── vector_data/         # FAISS index and document chunks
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

Add your Groq API key to `.env`:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b

RAG_TOP_K=8
RAG_MIN_SCORE=0.12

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

You can now upload documents and start asking questions!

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
5. Add your `GROQ_API_KEY` securely to the backend environment variables.
6. Deploy both services.
7. Open the frontend service URL and start using the application.

The frontend connects to the backend using the backend URL configured in the Render Blueprint.

### Deployment Notes

- Free hosting services may temporarily sleep after inactivity.
- The first request after inactivity may take longer.
- Uploaded documents and FAISS indexes are stored locally by default.
- Free hosting storage may be cleared after restarts or redeployments.
- For permanent document storage, configure persistent disk or external storage.

## Running Tests

To run the project test suite:

```bash
python -m pytest -v
```

## Future Improvements

- Support for additional document formats.
- Improved document retrieval and ranking.
- Persistent cloud document storage.
- User authentication and access control.
- Enhanced conversation history and document organization.

## License

Add your chosen open-source license here if you intend to distribute the project under one.

---

**AI Knowledge Assistant — Making document search and understanding easier with AI.**