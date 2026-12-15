
import unittest
from unittest.mock import Mock, patch

import numpy as np

from embeddings.embedder import Embedder
from rag.rag_pipeline import OUT_OF_SCOPE_ANSWER, RAGPipeline


class FakeEmbedder:
    def __init__(self):
        self.calls = []

    def embed(self, text):
        self.calls.append(text)
        return [1.0, 0.0]


class FakeLLM:
    def __init__(self, answer="Grounded answer."):
        self.answer_text = answer
        self.prompts = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        return self.answer_text


class FakeVectorStore:
    def __init__(self, chunks):
        self.chunks = chunks
        self.search_calls = 0

    def search(self, query_vector, top_k, min_score):
        self.search_calls += 1
        return [
            {"chunk": chunk, "score": chunk.get("score", 0.8)}
            for chunk in self.chunks[:top_k]
            if chunk.get("score", 0.8) >= min_score
        ]


def chunk(source, chunk_id=0, text="Evidence from this document."):
    return {
        "source": source,
        "chunk_id": chunk_id,
        "text": text,
        "score": 0.8,
    }


class RAGPipelineTests(unittest.TestCase):

    def make_pipeline(self, chunks, answer="Grounded answer."):
        llm = FakeLLM(answer)
        pipeline = RAGPipeline(
            embedder=FakeEmbedder(),
            llm=llm,
            vector_store=FakeVectorStore(chunks),
        )
        return pipeline, llm

    def test_week_number_selects_task_number_filename(self):
        pipeline, _ = self.make_pipeline([
            chunk("TASK 1 REPORT.pdf"),
            chunk("TASK 3 REPORT.pdf", 1),
        ])
        self.assertEqual(
            pipeline._requested_source("Tell me about the week 3 report document"),
            "TASK 3 REPORT.pdf",
        )

    def test_ordinal_task_matches_report(self):
        pipeline, _ = self.make_pipeline([
            chunk("TASK 3 REPORT.pdf"),
        ])
        self.assertEqual(
            pipeline._requested_source("Tell me about the 3rd task"),
            "TASK 3 REPORT.pdf",
        )

    def test_second_number_in_multiweek_filename_is_matchable(self):
        pipeline, _ = self.make_pipeline([
            chunk("WEEK 7 & 8.pdf"),
        ])
        self.assertEqual(
            pipeline._requested_source("What happened in week 8?"),
            "WEEK 7 & 8.pdf",
        )

    def test_single_report_overview_selects_its_document(self):
        pipeline, _ = self.make_pipeline([
            chunk("Annual Report.pdf"),
        ])
        self.assertEqual(
            pipeline._requested_source("Explain the report"),
            "Annual Report.pdf",
        )

    def test_unavailable_numbered_report_is_not_substituted_with_another(self):
        pipeline, llm = self.make_pipeline([
            chunk("TASK 3 REPORT.pdf"),
        ])
        result = pipeline.answer(
            "Tell me about task 4 report",
            recent_questions=["Tell me about task 3 report"],
        )
        self.assertIn("couldn't find an uploaded document", result["answer"])
        self.assertEqual(result["sources"], [])
        self.assertEqual(llm.prompts, [])

    def test_semantic_question_searches_all_documents(self):
        pipeline, llm = self.make_pipeline([
            chunk("TASK 1 REPORT.pdf", text="Nmap scanned a host."),
            chunk("TASK 3 REPORT.pdf", 1, text="Nmap found open ports."),
        ])
        result = pipeline.answer("What did Nmap find?")
        self.assertEqual(result["answer"], "Grounded answer.")
        self.assertEqual(len(result["sources"]), 2)
        self.assertIn("Nmap found open ports.", llm.prompts[0])
        self.assertIn("What did Nmap find?", llm.prompts[0])

    def test_specific_document_limits_retrieved_sources(self):
        pipeline, _ = self.make_pipeline([
            chunk("TASK 1 REPORT.pdf"),
            chunk("TASK 3 REPORT.pdf", 1),
        ])
        result = pipeline.answer("What happened in week 3?")
        self.assertEqual(
            {source["source"] for source in result["sources"]},
            {"TASK 3 REPORT.pdf"},
        )

    def test_no_relevant_chunks_returns_out_of_scope_without_llm_call(self):
        pipeline, llm = self.make_pipeline([
            {**chunk("TASK 3 REPORT.pdf"), "score": 0.0},
        ])
        result = pipeline.answer("What is quantum computing?")
        self.assertEqual(result, {"answer": OUT_OF_SCOPE_ANSWER, "sources": []})
        self.assertEqual(llm.prompts, [])

    def test_unrelated_embedding_scores_below_threshold_stay_out_of_scope(self):
        pipeline, llm = self.make_pipeline([
            {**chunk("TASK 3 REPORT.pdf"), "score": 0.41},
        ])
        with patch("rag.rag_pipeline.settings.RAG_MIN_SCORE", 0.45):
            result = pipeline.answer("What is the capital of Atlantis?")

        self.assertEqual(result, {"answer": OUT_OF_SCOPE_ANSWER, "sources": []})
        self.assertEqual(llm.prompts, [])

    def test_empty_knowledge_base_is_explicit(self):
        pipeline, llm = self.make_pipeline([])
        result = pipeline.answer("What happened?")
        self.assertIn("no indexed documents", result["answer"].lower())
        self.assertEqual(result["sources"], [])
        self.assertEqual(llm.prompts, [])

    def test_embedder_returns_normalized_deterministic_vectors(self):
        embedder = Embedder()
        vector = embedder.embed("A document passage.")

        self.assertEqual(vector.shape, (384,))
        self.assertEqual(vector.dtype, np.float32)
        self.assertAlmostEqual(float(np.linalg.norm(vector)), 1.0, places=6)

        np.testing.assert_array_equal(
            vector,
            embedder.embed("A document passage."),
        )

    def test_embedder_batches_locally_without_external_provider(self):
        embedder = Embedder()
        vectors = embedder.embed_many(["same input"] * 33)

        self.assertEqual(vectors.shape, (33, 384))
        self.assertEqual(vectors.dtype, np.float32)

        for vector in vectors:
            self.assertAlmostEqual(
                float(np.linalg.norm(vector)),
                1.0,
                places=5,
            )

    def test_answer_returns_one_relevant_statement_if_hosted_model_fails(self):
        pipeline, _ = self.make_pipeline([
            chunk(
                "exercise.txt",
                text=(
                    "Kali Linux and Metasploitable machines were used in "
                    "the exercise. The exercise lasted four weeks. A report "
                    "was delivered at the end."
                ),
            ),
        ])
        pipeline.llm.generate = Mock(
            side_effect=RuntimeError("Inference provider quota exhausted.")
        )

        result = pipeline.answer("What machines were used in the exercise?")

        self.assertIn("answer service is temporarily unavailable", result["answer"])
        self.assertIn("Kali Linux and Metasploitable", result["answer"])
        self.assertNotIn("four weeks", result["answer"])
        self.assertNotIn("- ", result["answer"])
        self.assertEqual(result["sources"][0]["source"], "exercise.txt")

    def test_answer_prompt_synthesizes_document_facts_and_labels_general_context(self):
        pipeline, llm = self.make_pipeline([
            chunk(
                "private-report.pdf",
                text="The device recorded 18.4°C on 12 May.",
            ),
        ])

        pipeline.answer("What temperature was recorded?")

        prompt = llm.prompts[0]
        self.assertIn("Preserve names, dates, quantities", prompt)
        self.assertIn("relevant, reliable general knowledge", prompt)
        self.assertIn('"Additional context"', prompt)
        self.assertIn("Never present outside knowledge as a claim made by the document", prompt)
        self.assertIn("Start with a direct answer", prompt)
        self.assertIn("Keep answers concise and complete", prompt)
        self.assertIn("Finish with a complete sentence", prompt)
        self.assertIn("Connect related facts", prompt)
        self.assertIn("Distinguish stated facts from interpretations", prompt)
        self.assertIn("Do not copy sentences with only minor changes", prompt)
        self.assertIn("If only part of the question is answered", prompt)
        self.assertNotIn("private-report.pdf", prompt)

    def test_source_metadata_contains_similarity_and_excerpt(self):
        pipeline, _ = self.make_pipeline([
            chunk("TASK 3 REPORT.pdf", text="Only this passage is evidence."),
        ])
        result = pipeline.answer("What is in the report?")
        self.assertEqual(result["sources"][0]["score"], 0.8)
        self.assertEqual(
            result["sources"][0]["text"],
            "Only this passage is evidence.",
        )

    def test_lexical_match_recovers_exact_terms_below_similarity_threshold(self):
        passage = chunk(
            "TASK 3 REPORT.pdf",
            text="Kali Linux and Metasploitable machines were used in the exercise.",
        )
        passage["score"] = 0.1
        pipeline, _ = self.make_pipeline([passage])

        result = pipeline.answer("What machines were used in the exercise?")

        self.assertEqual(result["sources"][0]["chunk_id"], 0)
        self.assertIn("Metasploitable", result["sources"][0]["text"])

    def test_report_overview_samples_each_matching_report(self):
        chunks = [
            chunk("TASK 3 REPORT.pdf", index, f"Task 3 section {index}")
            for index in range(5)
        ] + [
            chunk("TASK 5 REPORT.pdf", index, f"Task 5 section {index}")
            for index in range(5)
        ]
        pipeline, _ = self.make_pipeline(chunks)

        result = pipeline.answer("Summarize the entire report.")

        self.assertEqual(
            {source["source"] for source in result["sources"]},
            {"TASK 3 REPORT.pdf", "TASK 5 REPORT.pdf"},
        )

    def test_followup_points_from_both_uses_both_recently_named_documents(self):
        chunks = [
            chunk("TASK 3 REPORT.pdf", index, f"Task 3 section {index}")
            for index in range(4)
        ] + [
            chunk("TASK 4 REPORT.pdf", index, f"Task 4 section {index}")
            for index in range(4)
        ]
        pipeline, llm = self.make_pipeline(chunks)

        result = pipeline.answer(
            "Key points from both the document",
            recent_questions=[
                "Explain about the task 3 report",
                "Can you tell me about the task 4 report?",
            ],
        )

        self.assertEqual(
            {source["source"] for source in result["sources"]},
            {"TASK 3 REPORT.pdf", "TASK 4 REPORT.pdf"},
        )
        self.assertIn("Task 3 section", llm.prompts[0])
        self.assertIn("Task 4 section", llm.prompts[0])

    def test_uploaded_document_question_lists_indexed_sources(self):
        chunks = [
            chunk("TASK 3 REPORT.pdf"),
            chunk("TASK 4 REPORT.pdf", 1),
        ]
        embedder = FakeEmbedder()
        store = FakeVectorStore(chunks)
        llm = FakeLLM()
        pipeline = RAGPipeline(
            embedder=embedder,
            llm=llm,
            vector_store=store,
        )

        result = pipeline.answer("What are the documents uploaded?")

        self.assertEqual(
            result["answer"],
            "You have 2 documents uploaded:\n\n"
            "1. TASK 3 REPORT.pdf\n"
            "2. TASK 4 REPORT.pdf",
        )
        self.assertEqual(result["sources"], [])
        self.assertEqual(embedder.calls, [])
        self.assertEqual(store.search_calls, 0)
        self.assertEqual(llm.prompts, [])

    def test_inventory_question_patterns_are_direct_metadata_requests(self):
        questions = (
            "What documents are uploaded?",
            "How many documents are uploaded?",
            "List my documents",
            "What files do I have?",
            "Show uploaded files",
            "Which reports are available?",
            "How many PDFs are there?",
        )
        for question in questions:
            with self.subTest(question=question):
                self.assertTrue(
                    RAGPipeline._asks_for_document_inventory(question)
                )

    def test_pdf_count_only_counts_unique_pdf_sources(self):
        embedder = FakeEmbedder()
        store = FakeVectorStore([
            chunk("TASK 3 REPORT.pdf", 0),
            chunk("TASK 3 REPORT.pdf", 1),
            chunk("TASK 4 REPORT.pdf", 2),
            chunk("NOTES.txt", 3),
        ])
        llm = FakeLLM()
        pipeline = RAGPipeline(
            embedder=embedder,
            llm=llm,
            vector_store=store,
        )

        result = pipeline.answer("How many PDFs are there?")

        self.assertEqual(
            result["answer"],
            "You have 2 PDFs uploaded:\n\n"
            "1. TASK 3 REPORT.pdf\n"
            "2. TASK 4 REPORT.pdf",
        )
        self.assertEqual(result["sources"], [])
        self.assertEqual(embedder.calls, [])
        self.assertEqual(store.search_calls, 0)
        self.assertEqual(llm.prompts, [])

    def test_report_inventory_only_lists_report_filenames(self):
        pipeline, llm = self.make_pipeline([
            chunk("TASK 3 REPORT.pdf"),
            chunk("meeting-notes.txt", 1),
        ])

        result = pipeline.answer("Which reports are available?")

        self.assertEqual(
            result["answer"],
            "You have 1 report uploaded:\n\n1. TASK 3 REPORT.pdf",
        )
        self.assertEqual(result["sources"], [])
        self.assertEqual(llm.prompts, [])

    def test_indexed_document_metadata_is_unique_and_name_only(self):
        pipeline, _ = self.make_pipeline([
            chunk("TASK 3 REPORT.pdf", 0),
            chunk("TASK 3 REPORT.pdf", 1),
            chunk("TASK 4 REPORT.pdf", 2),
        ])

        self.assertEqual(
            pipeline.indexed_documents(),
            [
                {"name": "TASK 3 REPORT.pdf"},
                {"name": "TASK 4 REPORT.pdf"},
            ],
        )

    def test_content_question_about_report_is_not_inventory(self):
        self.assertFalse(
            RAGPipeline._asks_for_document_inventory(
                "What is in the report?"
            )
        )

    def test_specific_explanation_is_not_treated_as_a_document_overview(self):
        self.assertFalse(
            RAGPipeline._is_overview_question(
                "Explain how the report calculated its total cost."
            )
        )
        self.assertFalse(
            RAGPipeline._is_overview_question(
                "Explain the report's final recommendation."
            )
        )
        self.assertTrue(
            RAGPipeline._is_overview_question(
                "Explain the entire report."
            )
        )

    def test_direct_questions_rank_matching_chunks_and_limit_context(self):
        matching = chunk(
            "report.txt",
            text="The lighthouse is orange.",
        )
        matching["score"] = 0.55
        distractor = chunk(
            "report.txt",
            1,
            text="The harbor has several shipping routes.",
        )
        distractor["score"] = 0.65
        additional_chunks = [
            chunk("report.txt", index, f"Section {index} discusses unrelated details.")
            for index in range(2, 8)
        ]
        for item in additional_chunks:
            item["score"] = 0.6

        pipeline, _ = self.make_pipeline(
            [matching, distractor, *additional_chunks]
        )

        results = pipeline._retrieve(
            "What color is the lighthouse?",
            [1.0, 0.0],
            [],
        )

        self.assertEqual(results[0]["chunk"]["text"], "The lighthouse is orange.")
        self.assertLessEqual(len(results), 4)

if __name__ == "__main__":
    unittest.main()
