from pathlib import Path
import shutil
import uuid

from document_ai.indexer import DocumentIndexer
from vector_store.faiss_store import FAISSVectorStore


UPLOAD_FOLDER = Path("uploads")
VECTOR_FOLDER = Path("vector_data")

SUPPORTED_EXTENSIONS = {
    ".txt",
    ".pdf",
    ".docx"
}


class DocumentManager:

    def __init__(self, user_id=None, upload_root=None, vector_root=None):
        upload_root = Path(upload_root or UPLOAD_FOLDER)
        vector_root = Path(vector_root or VECTOR_FOLDER)

        if user_id is not None:
            try:
                user_id = uuid.UUID(user_id).hex
            except (TypeError, ValueError, AttributeError) as error:
                raise ValueError("Invalid user identifier.") from error
            self.upload_folder = upload_root / user_id
            self.vector_folder = vector_root / user_id
        else:
            self.upload_folder = upload_root
            self.vector_folder = vector_root

        self.upload_folder.mkdir(parents=True, exist_ok=True)
        self.vector_folder.parent.mkdir(parents=True, exist_ok=True)
        self.indexer = DocumentIndexer(vector_folder=self.vector_folder)

    # ------------------------------------------
    # LIST DOCUMENTS
    # ------------------------------------------

    def list_documents(self):

        documents = []

        for file_path in self.upload_folder.iterdir():

            if not file_path.is_file():
                continue

            if (
                file_path.suffix.lower()
                not in SUPPORTED_EXTENSIONS
            ):
                continue

            documents.append({
                "filename": file_path.name,
                "size": file_path.stat().st_size
            })

        return documents

    # ------------------------------------------
    # CHECK DOCUMENT
    # ------------------------------------------

    def document_exists(self, filename):

        if Path(filename.replace("\\", "/")).name != filename:
            return False

        file_path = self.upload_folder / filename

        return file_path.exists()

    # ------------------------------------------
    # DELETE DOCUMENT
    # ------------------------------------------

    def delete_document(self, filename):

        if Path(filename.replace("\\", "/")).name != filename:
            raise FileNotFoundError("Document not found.")

        file_path = self.upload_folder / filename

        if not file_path.exists():

            raise FileNotFoundError(
                "Document not found."
            )

        file_path.unlink()

        return self.rebuild_index()

    # ------------------------------------------
    # REINDEX DOCUMENT
    # ------------------------------------------

    def reindex_document(self, filename):

        if Path(filename.replace("\\", "/")).name != filename:
            raise FileNotFoundError("Document not found.")

        file_path = self.upload_folder / filename

        if not file_path.exists():

            raise FileNotFoundError(
                "Document not found."
            )

        return self.rebuild_index()

    # ------------------------------------------
    # REBUILD COMPLETE VECTOR INDEX
    # ------------------------------------------

    def rebuild_index(self):

        documents = []

        for file_path in self.upload_folder.iterdir():

            if not file_path.is_file():
                continue

            if (
                file_path.suffix.lower()
                not in SUPPORTED_EXTENSIONS
            ):
                continue

            documents.append(file_path)

        # ------------------------------------------
        # NO DOCUMENTS
        # ------------------------------------------

        if not documents:

            if self.vector_folder.exists():
                shutil.rmtree(self.vector_folder)

            return {
                "documents": 0,
                "chunks": 0
            }

        # ------------------------------------------
        # CREATE EMPTY VECTOR STORE
        # ------------------------------------------

        store = FAISSVectorStore.create()

        total_chunks = 0

        # ------------------------------------------
        # INDEX EACH DOCUMENT
        # ------------------------------------------

        for file_path in documents:

            result = (
                self.indexer.index_document_into_store(
                    file_path,
                    file_path.name,
                    store,
                )
            )

            if result is None:

                raise RuntimeError(
                    "Document indexing returned no result."
                )

            total_chunks += result[
                "chunks_added"
            ]

        # ------------------------------------------
        # SAVE VECTOR STORE
        # ------------------------------------------

        store.save(str(self.vector_folder))

        return {
            "documents": len(documents),
            "chunks": total_chunks
        }