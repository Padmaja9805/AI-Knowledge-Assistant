import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

from backend import main
from backend.database.users import get_user_by_email
from config.settings import settings


class FakeEmbedder:
    def embed(self, text):
        return self.embed_many([text])[0]

    def embed_many(self, texts):
        vectors = np.zeros((len(texts), 384), dtype=np.float32)
        vectors[:, 0] = 1.0
        return vectors


class UnavailableLLM:
    def generate(self, prompt):
        raise RuntimeError("Not configured during tests.")


class UserDocumentIsolationTests(unittest.TestCase):
    def test_accounts_only_list_query_and_delete_their_own_documents(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            from document_ai import indexer
            from rag import rag_pipeline

            with (
                patch.object(
                    settings,
                    "JWT_SECRET_KEY",
                    "test-secret-key-with-at-least-32-characters",
                ),
                patch.object(
                    settings,
                    "USER_DATABASE_PATH",
                    str(root / "users.sqlite3"),
                ),
                patch.object(main, "UPLOAD_FOLDER", root / "uploads"),
                patch.object(main, "VECTOR_FOLDER", root / "vector_data"),
                patch.object(indexer, "Embedder", FakeEmbedder),
                patch.object(rag_pipeline, "Embedder", FakeEmbedder),
                patch.object(rag_pipeline, "GroqService", UnavailableLLM),
                TestClient(main.app) as client,
            ):
                first = client.post(
                    "/auth/register",
                    json={
                        "email": "first@example.com",
                        "password": "first-user-password",
                    },
                )
                second = client.post(
                    "/auth/register",
                    json={
                        "email": "second@example.com",
                        "password": "second-user-password",
                    },
                )
                self.assertEqual(first.status_code, 200)
                self.assertEqual(second.status_code, 200)
                login = client.post(
                    "/auth/login",
                    json={
                        "email": "FIRST@example.com",
                        "password": "first-user-password",
                    },
                )
                self.assertEqual(login.status_code, 200)
                rejected_login = client.post(
                    "/auth/login",
                    json={
                        "email": "first@example.com",
                        "password": "incorrect-password",
                    },
                )
                self.assertEqual(rejected_login.status_code, 401)
                self.assertEqual(
                    rejected_login.json()["detail"],
                    "The email or password is incorrect. "
                    "Please check both and try again.",
                )
                first_headers = {
                    "Authorization": f"Bearer {first.json()['access_token']}"
                }
                second_headers = {
                    "Authorization": f"Bearer {second.json()['access_token']}"
                }

                self.assertEqual(client.get("/documents").status_code, 401)
                upload = client.post(
                    "/upload",
                    headers=first_headers,
                    files={
                        "file": (
                            "lighthouse.txt",
                            b"The orange lighthouse stands beside the harbor.",
                            "text/plain",
                        )
                    },
                )
                self.assertEqual(upload.status_code, 200, upload.text)

                first_documents = client.get(
                    "/documents",
                    headers=first_headers,
                )
                second_documents = client.get(
                    "/documents",
                    headers=second_headers,
                )
                self.assertEqual(
                    [item["filename"] for item in first_documents.json()["documents"]],
                    ["lighthouse.txt"],
                )
                self.assertEqual(second_documents.json()["documents"], [])

                second_answer = client.post(
                    "/ask",
                    headers=second_headers,
                    json={"question": "What color is the lighthouse?"},
                )
                self.assertIn("no indexed documents", second_answer.json()["answer"])

                first_answer = client.post(
                    "/ask",
                    headers=first_headers,
                    json={"question": "What color is the lighthouse?"},
                )
                self.assertEqual(first_answer.status_code, 200)
                self.assertIn("orange", first_answer.json()["answer"].lower())
                self.assertNotIn("sources", first_answer.json())

                forbidden_delete = client.delete(
                    "/documents/lighthouse.txt",
                    headers=second_headers,
                )
                self.assertEqual(forbidden_delete.status_code, 404)
                user_id = get_user_by_email("first@example.com")["id"]
                self.assertTrue(
                    (root / "uploads" / user_id / "lighthouse.txt").exists()
                )


if __name__ == "__main__":
    unittest.main()
