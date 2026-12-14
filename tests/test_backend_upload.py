import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import UploadFile

from backend import main
from document_ai.indexer import DocumentIndexer
from document_ai.manager import DocumentManager
from rag.rag_pipeline import RAGPipeline
from vector_store.faiss_store import IncompatibleEmbeddingError


class UploadRouteTests(unittest.TestCase):
    def test_local_indexing_and_answer_fallback_need_no_hosted_provider(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            upload_folder = root / "uploads"
            vector_folder = root / "vector_data"
            upload_folder.mkdir()
            llm = Mock()
            llm.generate.side_effect = RuntimeError(
                "Inference provider credits are unavailable."
            )

            with (
                patch("document_ai.indexer.VECTOR_FOLDER", vector_folder),
                patch("document_ai.manager.UPLOAD_FOLDER", upload_folder),
                patch("document_ai.manager.VECTOR_FOLDER", vector_folder),
                patch("rag.rag_pipeline.VECTOR_FOLDER", vector_folder),
            ):
                indexer = DocumentIndexer()
                manager = DocumentManager()
                pipeline = RAGPipeline(llm=llm)
                upload = UploadFile(
                    filename="lighthouse.txt",
                    file=BytesIO(
                        b"The orange lighthouse stands beside a quiet harbor."
                    ),
                )

                with (
                    patch.object(main, "UPLOAD_FOLDER", upload_folder),
                    patch.object(main, "document_indexer", indexer),
                    patch.object(main, "document_manager", manager),
                    patch.object(main, "rag_pipeline", pipeline),
                ):
                    uploaded = main.upload_document(upload)
                    result = main.ask_question(
                        main.QuestionRequest(
                            question="What color is the lighthouse?"
                        )
                    )

            self.assertGreater(uploaded["chunks_added"], 0)
            self.assertIn("orange", result["answer"])
            self.assertEqual(result["sources"][0]["source"], "lighthouse.txt")

    def test_upload_rebuilds_incompatible_index_before_adding_new_vectors(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            indexer = Mock()
            indexer.index_document.side_effect = IncompatibleEmbeddingError(
                "Embedding metadata is missing."
            )
            manager = Mock()
            store = Mock()
            store.chunks = [
                {"source": "existing.txt"},
                {"source": "new.txt"},
                {"source": "new.txt"},
            ]
            pipeline = Mock()
            upload = UploadFile(
                filename="new.txt",
                file=BytesIO(b"new document"),
            )

            with (
                patch.object(
                    main,
                    "UPLOAD_FOLDER",
                    Path(temporary_directory),
                ),
                patch.object(main, "document_indexer", indexer),
                patch.object(main, "document_manager", manager),
                patch.object(main, "rag_pipeline", pipeline),
                patch.object(main.FAISSVectorStore, "load", return_value=store),
            ):
                result = main.upload_document(upload)

            self.assertEqual(result["filename"], "new.txt")
            self.assertEqual(result["chunks_added"], 2)
            manager.rebuild_index.assert_called_once_with()
            pipeline.refresh.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
