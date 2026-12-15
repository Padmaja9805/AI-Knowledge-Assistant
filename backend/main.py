from contextlib import asynccontextmanager
from pathlib import Path
import shutil

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field, field_validator

from backend.auth.dependencies import get_current_user
from backend.auth.jwt_handler import create_access_token
from backend.auth.security import hash_password, verify_password
from backend.database.users import (
    EMAIL_PATTERN,
    create_user,
    get_user_by_email,
    initialize_database,
)
from config.settings import settings
from document_ai.manager import DocumentManager
from rag.rag_pipeline import RAGPipeline
from utils.logger import get_logger
from vector_store.faiss_store import (
    FAISSVectorStore,
    IncompatibleEmbeddingError,
)


logger = get_logger(__name__)
UPLOAD_FOLDER = Path("uploads")
VECTOR_FOLDER = Path("vector_data")
ALLOWED_EXTENSIONS = {".txt", ".pdf", ".docx"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


@asynccontextmanager
async def lifespan(_app):
    initialize_database()
    yield


app = FastAPI(
    title="AI Knowledge Assistant",
    description="Private, document-grounded question answering.",
    version="2.0.0",
    lifespan=lifespan,
)


class CredentialsRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        value = value.strip().lower()
        if not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("Enter a valid email address.")
        return value


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=5000)
    recent_questions: list[str] = Field(default_factory=list, max_length=8)


def _document_manager(user):
    return DocumentManager(
        user_id=user["id"],
        upload_root=UPLOAD_FOLDER,
        vector_root=VECTOR_FOLDER,
    )


def _user_pipeline(user):
    manager = _document_manager(user)
    return RAGPipeline(vector_folder=manager.vector_folder)


@app.get("/")
def home():
    return {"message": "AI Knowledge Assistant API is running", "status": "healthy"}


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "llm": bool(settings.GROQ_API_KEY),
    }


@app.post("/auth/register")
def register(request: CredentialsRequest):
    if not settings.JWT_SECRET_KEY or len(settings.JWT_SECRET_KEY) < 32:
        raise HTTPException(
            status_code=503,
            detail=(
                "Sign-in is not configured. Set a random JWT_SECRET_KEY "
                "of at least 32 characters and restart the backend."
            ),
        )

    user = create_user(request.email, hash_password(request.password))
    if user is None:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )
    return {
        "access_token": create_access_token(user["id"]),
        "token_type": "bearer",
        "email": user["email"],
    }


@app.post("/auth/login")
def login(request: CredentialsRequest):
    if not settings.JWT_SECRET_KEY or len(settings.JWT_SECRET_KEY) < 32:
        raise HTTPException(
            status_code=503,
            detail=(
                "Sign-in is not configured. Set a random JWT_SECRET_KEY "
                "of at least 32 characters and restart the backend."
            ),
        )

    user = get_user_by_email(request.email)
    if user is None or not verify_password(
        request.password,
        user["password_hash"],
    ):
        raise HTTPException(
            status_code=401,
            detail=(
                "The email or password is incorrect. "
                "Please check both and try again."
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {
        "access_token": create_access_token(user["id"]),
        "token_type": "bearer",
        "email": user["email"],
    }


@app.post("/ask")
def ask_question(
    request: QuestionRequest,
    current_user: dict = Depends(get_current_user),
):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question must not be empty.")

    try:
        result = _user_pipeline(current_user).answer(
            question,
            recent_questions=request.recent_questions,
        )
        return {"answer": result["answer"]}
    except Exception as error:
        logger.exception("Question answering failed.")
        raise HTTPException(
            status_code=503,
            detail=f"Question answering failed: {error}",
        ) from error


@app.post("/upload")
def upload_document(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file selected.")

    filename = Path(file.filename.replace("\\", "/")).name
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload TXT, PDF, or DOCX.",
        )

    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)
    if file_size > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Files must be 20 MB or smaller.",
        )

    manager = _document_manager(current_user)
    file_path = manager.upload_folder / filename
    if file_path.exists():
        raise HTTPException(
            status_code=409,
            detail="This document already exists in your library.",
        )

    try:
        with file_path.open("wb") as saved_file:
            shutil.copyfileobj(file.file, saved_file)

        try:
            result = manager.indexer.index_document(file_path, filename)
        except IncompatibleEmbeddingError:
            logger.info(
                "Existing user index uses a different embedding method; "
                "rebuilding the user's index."
            )
            manager.rebuild_index()
            store = FAISSVectorStore.load(str(manager.vector_folder))
            result = {
                "chunks_added": sum(
                    chunk.get("source") == filename
                    for chunk in store.chunks
                ),
                "source": filename,
            }
        if not result:
            raise RuntimeError("Document indexing returned no result.")

        logger.info(
            "Indexed document %s with %d chunks.",
            filename,
            result["chunks_added"],
        )
        return {
            "message": "Document uploaded and indexed successfully.",
            "filename": filename,
            "chunks_added": result["chunks_added"],
        }
    except Exception as error:
        logger.exception("Document upload or indexing failed: %s", filename)
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to upload and index the document: {error}",
        ) from error


@app.get("/documents")
def get_documents(current_user: dict = Depends(get_current_user)):
    try:
        documents = _document_manager(current_user).list_documents()
        return {"documents": documents, "count": len(documents)}
    except Exception as error:
        logger.exception("Document listing failed.")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve documents: {error}",
        ) from error


@app.delete("/documents/{filename}")
def delete_document(
    filename: str,
    current_user: dict = Depends(get_current_user),
):
    try:
        result = _document_manager(current_user).delete_document(filename)
        return {
            "message": "Document deleted successfully.",
            "filename": filename,
            "rebuild": result,
        }
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="Document not found.") from error
    except Exception as error:
        logger.exception("Document deletion failed: %s", filename)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to delete document: {error}",
        ) from error


@app.post("/documents/{filename}/reindex")
def reindex_document(
    filename: str,
    current_user: dict = Depends(get_current_user),
):
    try:
        result = _document_manager(current_user).reindex_document(filename)
        return {
            "message": "Knowledge base re-indexed successfully.",
            "filename": filename,
            "documents": result["documents"],
            "chunks": result["chunks"],
        }
    except FileNotFoundError as error:
        raise HTTPException(status_code=404, detail="Document not found.") from error
    except Exception as error:
        logger.exception("Document re-indexing failed: %s", filename)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to re-index documents: {error}",
        ) from error
