import os
import sys
import tempfile
import types
import unittest
from unittest.mock import patch


def _install_audio_stubs():
    if "faster_whisper" not in sys.modules:
        whisper = types.ModuleType("faster_whisper")

        class WhisperModel:
            def __init__(self, *args, **kwargs):
                pass

        whisper.WhisperModel = WhisperModel
        sys.modules["faster_whisper"] = whisper

    if "ctranslate2" not in sys.modules:
        ctranslate2 = types.ModuleType("ctranslate2")
        ctranslate2.get_cuda_device_count = lambda: 0
        sys.modules["ctranslate2"] = ctranslate2

    if "piper" not in sys.modules:
        piper = types.ModuleType("piper")

        class PiperVoice:
            @staticmethod
            def load(path):
                return object()

        piper.PiperVoice = PiperVoice
        sys.modules["piper"] = piper

        piper_config = types.ModuleType("piper.config")

        class SynthesisConfig:
            def __init__(self, **kwargs):
                pass

        piper_config.SynthesisConfig = SynthesisConfig
        sys.modules["piper.config"] = piper_config


_install_audio_stubs()

import app.database as database  # noqa: E402
import app.dictionary as dictionary  # noqa: E402
import app.tutor_engine as engine  # noqa: E402


THEORY = {
    "title": "Verb to Be",
    "explanation_pt": "Explicação curta.",
    "common_pitfall_pt": "Esquecer o verbo.",
    "examples": [
        {
            "target_sentence": "I am a developer.",
            "portuguese_translation": "Eu sou desenvolvedor.",
            "usage_note": "Primeira pessoa.",
        },
        {
            "target_sentence": "She is a teacher.",
            "portuguese_translation": "Ela é professora.",
            "usage_note": "Terceira pessoa.",
        },
        {
            "target_sentence": "They are students.",
            "portuguese_translation": "Eles são estudantes.",
            "usage_note": "Plural.",
        },
    ],
}

MODULE = {
    "id": 2,
    "language": "en",
    "level": "A1",
    "order_index": 2,
    "module_type": "grammar",
    "title": "Verb to Be",
    "objective": "Usar o verbo to be.",
}

SPANISH_THEORY = {
    "title": "Verbo ser",
    "explanation_pt": "Explicacao curta.",
    "common_pitfall_pt": "Cuidado com ser e estar.",
    "examples": [
        {
            "target_sentence": "Yo soy estudiante.",
            "portuguese_translation": "Eu sou estudante.",
            "usage_note": "",
        },
        {
            "target_sentence": "Ella esta en casa.",
            "portuguese_translation": "Ela esta em casa.",
            "usage_note": "",
        },
        {
            "target_sentence": "Ellos son amigos.",
            "portuguese_translation": "Eles sao amigos.",
            "usage_note": "",
        },
    ],
}

SPANISH_MODULE = {
    "id": 21,
    "language": "es",
    "level": "A1",
    "order_index": 1,
    "module_type": "grammar",
    "title": "Verbo ser",
    "objective": "Usar ser y estar.",
}


class LessonEngineTests(unittest.TestCase):
    def _activities(self, theory=THEORY, module=MODULE):
        return engine._postprocess_activities(
            engine._fallback_activities(theory, module), module["id"]
        )

    def test_validator_rejects_fill_blank_without_gap(self):
        activities = self._activities()
        activities[1]["prompt"] = "I have a job."
        errors = engine._validate_activities(activities, "en")
        self.assertTrue(any("lacuna" in error for error in errors))

    def test_validator_rejects_long_fill_blank_answer(self):
        activities = self._activities()
        activities[1]["answer"] = "I am an employee."
        errors = engine._validate_activities(activities, "en")
        self.assertTrue(any("longa" in error for error in errors))

    def test_validator_rejects_reorder_leak(self):
        activities = self._activities()
        activities[3]["prompt"] = activities[3]["answer"]
        errors = engine._validate_activities(activities, "en")
        self.assertTrue(any("frase pronta" in error for error in errors))

    def test_validator_rejects_listen_leak(self):
        activities = self._activities()
        activities[5]["prompt"] = f"Listen: {activities[5]['answer']}"
        errors = engine._validate_activities(activities, "en")
        self.assertTrue(any("texto do" in error for error in errors))

    def test_translate_checks_english_target(self):
        activities = self._activities()
        activities[4]["prompt"] = "I like reading."
        activities[4]["answer"] = "Eu gosto de ler."
        errors = engine._validate_activities(activities, "en")
        self.assertTrue(any("frase em portugu" in error for error in errors))
        self.assertTrue(any("ingl" in error for error in errors))

    def test_translate_checks_spanish_target(self):
        activities = self._activities(SPANISH_THEORY, SPANISH_MODULE)
        self.assertEqual(engine._validate_activities(activities, "es"), [])
        activities[4]["answer"] = "Eu gosto de ler."
        errors = engine._validate_activities(activities, "es")
        self.assertTrue(any("espanhol" in error for error in errors))

    def test_fallback_example_bank_is_distinct_and_translated(self):
        for lang in ("en", "es"):
            for level in ("A1", "A2", "B1", "B2", "C1"):
                examples = engine._fallback_examples_for(lang, level)
                self.assertEqual(len(examples), 3)
                self.assertEqual(len({item["target_sentence"] for item in examples}), 3)
                self.assertTrue(all(item["portuguese_translation"] for item in examples))

    def test_normalize_answer_strips_accents_and_punctuation(self):
        self.assertEqual(engine.normalize_answer("  ¿Dónde   está? "), "donde esta")

    def test_normalize_answer_preserves_spanish_enye(self):
        self.assertEqual(engine.normalize_answer("El niño está"), "el niño esta")
        self.assertNotEqual(
            engine.normalize_answer("año"), engine.normalize_answer("ano")
        )

    def test_multiple_choice_options_are_shuffled(self):
        not_first_seen = False
        for module_id in range(1, 21):
            activities = engine._postprocess_activities(
                engine._fallback_activities(THEORY, MODULE), module_id
            )
            choice = next(item for item in activities if item["kind"] == "multiple_choice")
            self.assertIn(choice["answer"], choice["options"])
            if choice["options"] and choice["options"][0] != choice["answer"]:
                not_first_seen = True
        self.assertTrue(not_first_seen)

    def test_multiple_choice_is_exact_after_normalization(self):
        activity = {"kind": "multiple_choice", "answer": "She is here."}
        self.assertTrue(engine.evaluate_activity(activity, "she IS here"))
        self.assertFalse(engine.evaluate_activity(activity, "She are here"))

    def test_fill_blank_accepts_alternatives(self):
        activity = {
            "kind": "fill_blank",
            "answer": "going to",
            "acceptable_answers": ["gonna"],
        }
        self.assertTrue(engine.evaluate_activity(activity, "GONNA"))
        self.assertTrue(engine.evaluate_activity(activity, "going to"))
        self.assertFalse(engine.evaluate_activity(activity, "go"))

    def test_reorder_requires_token_order(self):
        activity = {"kind": "reorder", "answer": "I am here"}
        self.assertTrue(engine.evaluate_activity(activity, "i am here"))
        self.assertFalse(engine.evaluate_activity(activity, "here am i"))

    def test_fallback_board_is_valid(self):
        activities = engine._postprocess_activities(
            engine._fallback_activities(THEORY, MODULE), MODULE["id"]
        )
        board = {
            "title": THEORY["title"],
            "explanation_pt": THEORY["explanation_pt"],
            "examples": THEORY["examples"],
            "common_pitfall_pt": THEORY["common_pitfall_pt"],
            "activities": activities,
            "consolidation_prompt": "",
        }
        self.assertEqual(engine.validate_board(board), [])
        self.assertEqual([item["kind"] for item in activities], [kind for kind, _ in engine.LESSON_ACTIVITY_PLAN])
        self.assertEqual([item["phase"] for item in activities], [phase for _, phase in engine.LESSON_ACTIVITY_PLAN])

    def test_fallback_reorder_options_are_the_answer_tokens(self):
        activities = engine._postprocess_activities(
            engine._fallback_activities(THEORY, MODULE), MODULE["id"]
        )
        reorder = activities[3]
        self.assertEqual(sorted(reorder["options"]), sorted(reorder["answer"].split()))

    def test_fallback_listen_has_audio(self):
        activities = engine._postprocess_activities(
            engine._fallback_activities(THEORY, MODULE), MODULE["id"]
        )
        listen = activities[5]
        self.assertTrue(listen["audio_text"])
        self.assertEqual(listen["audio_text"], listen["answer"])

    def test_sanitize_board_hides_solutions(self):
        activities = engine._postprocess_activities(
            engine._fallback_activities(THEORY, MODULE), MODULE["id"]
        )
        board = {
            "title": THEORY["title"],
            "explanation_pt": THEORY["explanation_pt"],
            "examples": THEORY["examples"],
            "common_pitfall_pt": THEORY["common_pitfall_pt"],
            "activities": activities,
            "consolidation_prompt": "",
        }
        public = engine.sanitize_board(board)
        for activity in public["activities"]:
            self.assertNotIn("answer", activity)
            self.assertNotIn("acceptable_answers", activity)
            self.assertNotIn("explanation_pt", activity)
            self.assertNotIn("audio_text", activity)
            self.assertIn("has_audio", activity)

    def test_generate_lesson_board_falls_back_when_activities_fail(self):
        def fake_generation(messages, schema, temperature, validator, max_attempts=3):
            if "activities" in schema.get("properties", {}):
                raise ValueError("invalid activities")
            return THEORY

        with patch.object(engine, "get_curriculum", return_value={"modules": []}), patch.object(
            engine, "build_memory_context", return_value=""
        ), patch.object(engine, "get_top_weaknesses", return_value=[]), patch.object(
            engine, "_generate_with_validation", side_effect=fake_generation
        ), patch.object(
            engine, "_translate_to_portuguese", side_effect=lambda text, lang: "Tradução."
        ):
            board = engine.generate_lesson_board(MODULE)
        self.assertEqual(len(board.activities), 7)
        self.assertEqual(engine.validate_board(board.model_dump()), [])


class ConversationMemoryTests(unittest.TestCase):
    def test_relevant_memories_require_token_overlap(self):
        memories = [
            {
                "id": 1,
                "category": "topic",
                "content": "Está lendo um livro sobre crescimento muscular.",
                "keywords": ["fitness"],
                "importance": 5,
                "last_seen_at": database._now(),
            }
        ]
        with patch.object(database, "get_memories", return_value=memories):
            self.assertEqual(database.get_relevant_memories("en", "How do I order coffee?"), [])
        with patch.object(database, "get_memories", return_value=memories):
            self.assertTrue(database.get_relevant_memories("en", "I am reading a book about fitness"))

    def test_prompt_omits_irrelevant_summary_and_never_forces_question(self):
        context = {"scenario": "debate", "summary": "Loves muscle growth on a strict budget."}
        with patch.object(engine, "get_session_context", return_value=context), patch.object(
            engine, "get_top_weaknesses", return_value=[]
        ), patch.object(engine, "build_memory_context", return_value=""):
            prompt = engine.build_system_prompt("en", "A2", "How do I order coffee?")
        self.assertNotIn("muscle growth", prompt)
        self.assertNotIn("ALWAYS end", prompt)
        self.assertIn("Answer the student's question first", prompt)

    def test_prompt_includes_relevant_summary(self):
        context = {"scenario": "daily", "summary": "Reads David Goggins books."}
        with patch.object(engine, "get_session_context", return_value=context), patch.object(
            engine, "get_top_weaknesses", return_value=[]
        ), patch.object(engine, "build_memory_context", return_value=""):
            prompt = engine.build_system_prompt("en", "B1", "I finished a David Goggins book")
        self.assertIn("Reads David Goggins books", prompt)


class LessonDatabaseTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_db_path = database.DB_PATH
        database.DB_PATH = os.path.join(self._tmp.name, "test.db")
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self._old_db_path
        self._tmp.cleanup()

    def _first_module(self):
        connection = database.get_connection()
        row = connection.execute(
            "SELECT * FROM curriculum_modules WHERE language = 'en' ORDER BY order_index LIMIT 1"
        ).fetchone()
        connection.close()
        return database._row_to_module(row)

    def test_schema_has_lesson_columns_and_table(self):
        connection = database.get_connection()
        columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(curriculum_modules)").fetchall()
        }
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        connection.close()
        self.assertIn("activity_index", columns)
        self.assertIn("activity_results", columns)
        self.assertIn("lesson_boards", tables)

    def test_board_roundtrip_and_progress(self):
        module = self._first_module()
        board = {
            "title": "Board",
            "explanation_pt": "x",
            "examples": [],
            "common_pitfall_pt": "y",
            "activities": [{"kind": "fill_blank", "phase": "practice", "prompt": "a", "answer": "a"}],
        }
        database.save_lesson_board(module["id"], board)
        self.assertEqual(database.get_lesson_board(module["id"])["title"], "Board")

        database.update_module_progress(
            module["id"],
            activity_index=1,
            activity_results=[{"index": 0, "status": "correct", "answer": "a"}],
            score=100,
        )
        snapshot = database.get_lesson_snapshot(module["id"])
        self.assertEqual(snapshot["progress"]["activity_index"], 1)
        self.assertEqual(snapshot["progress"]["correct"], 1)
        self.assertEqual(snapshot["progress"]["total"], 1)
        self.assertEqual(database.get_module(module["id"])["activity_results"][0]["status"], "correct")

    def test_reset_preserves_board_and_clears_progress(self):
        module = self._first_module()
        database.save_lesson_board(module["id"], {"title": "Board", "activities": []})
        database.update_module_progress(
            module["id"],
            activity_index=2,
            activity_results=[{"index": 0, "status": "correct"}],
        )
        database.reset_lesson(module["id"])
        snapshot = database.get_lesson_snapshot(module["id"])
        self.assertEqual(snapshot["board"]["title"], "Board")
        self.assertEqual(snapshot["progress"]["activity_index"], 0)
        self.assertEqual(snapshot["progress"]["activity_results"], [])

    def test_static_lessons_seed_validates_and_populates_db(self):
        seed = database.load_lessons_seed()
        self.assertEqual(len(seed.get("en", {})), 40)
        self.assertEqual(len(seed.get("es", {})), 40)
        for lang in ("en", "es"):
            for board in seed[lang].values():
                self.assertEqual(engine.validate_board(board, lang), [])
        module = self._first_module()
        snapshot = database.get_lesson_snapshot(module["id"])
        self.assertIsNotNone(snapshot["board"])
        self.assertEqual(snapshot["board"].get("source"), "static-v1")

    def _flashcard_id(self, term):
        connection = database.get_connection()
        row = connection.execute(
            "SELECT id FROM flashcards WHERE LOWER(term) = LOWER(?)", (term,)
        ).fetchone()
        connection.close()
        return row["id"]

    def test_flashcard_update_resets_srs_and_rejects_duplicate(self):
        database.save_flashcard("en", "A1", "hello", "olá", "Greetings")
        card_id = self._flashcard_id("hello")
        database.grade_flashcard(card_id, "good")
        updated = database.update_flashcard(card_id, "hello", "oi", "Greetings", "A1")
        self.assertEqual(updated["translation"], "oi")
        self.assertEqual(updated["mastered_count"], 0)
        self.assertEqual(updated["reps"], 0)
        self.assertIsNotNone(updated["next_review_at"])

        database.save_flashcard("en", "A1", "bye", "tchau", "Greetings")
        with self.assertRaises(ValueError):
            database.update_flashcard(card_id, "bye", "oi", "Greetings")
        self.assertIsNone(database.update_flashcard(999999, "x", "y"))

    def test_grade_hard_increments_reps_and_missing_cards_return_false(self):
        database.save_flashcard("en", "A1", "cat", "gato")
        card_id = self._flashcard_id("cat")
        self.assertTrue(database.grade_flashcard(card_id, "hard"))
        connection = database.get_connection()
        row = connection.execute(
            "SELECT reps FROM flashcards WHERE id = ?", (card_id,)
        ).fetchone()
        connection.close()
        self.assertEqual(row["reps"], 1)
        self.assertFalse(database.grade_flashcard(999999, "good"))
        self.assertFalse(database.delete_flashcard(999999))
        self.assertTrue(database.delete_flashcard(card_id))
        self.assertFalse(database.delete_flashcard(card_id))

    def test_log_mistake_deduplicates_identical_errors(self):
        for _ in range(3):
            database.log_mistake("en", "B1", "I goed yesterday.", True, "I went yesterday.", "Past", "note")
        items = database.get_review_items("en")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["attempts"], 3)

    def test_translation_cache_and_dictionary_layers(self):
        dictionary.store_cache("en", "hello", "olá", source="llm", context="Hello there")
        self.assertEqual(dictionary.lookup_cache("en", "hello", "Hello there"), "olá")
        self.assertIsNone(dictionary.lookup_cache("en", "hello", "other context"))
        dictionary.store_cache("en", "hello", "olá", source="llm")
        self.assertEqual(dictionary.lookup_cache("en", "hello", "other context"), "olá")

        import json as _json

        source_path = os.path.join(self._tmp.name, "kaikki.jsonl")
        entries = [
            {
                "word": "run", "lang_code": "en", "pos": "verb",
                "forms": [{"word": "ran"}],
                "senses": [{"glosses": ["to move fast"], "translations": [
                    {"lang_code": "pt", "word": "correr"},
                    {"lang_code": "es", "word": "correr"},
                ]}],
            },
            {
                "word": "perro", "lang_code": "es", "pos": "noun",
                "translations": [{"lang_code": "pt", "word": "cão"}],
            },
        ]
        with open(source_path, "w", encoding="utf-8") as handle:
            for entry in entries:
                handle.write(_json.dumps(entry, ensure_ascii=False) + "\n")
        db_path = os.path.join(self._tmp.name, "dictionary.db")
        result = dictionary.build_dictionary_db([source_path], db_path)
        self.assertGreaterEqual(result["entries"], 3)
        found = dictionary.lookup_dictionary_db("en", "ran", db_path=db_path)
        self.assertEqual(found["translation"], "correr")
        self.assertEqual(found["source"], "dictionary")
        found_es = dictionary.lookup_dictionary_db("es", "PERRO", db_path=db_path)
        self.assertEqual(found_es["translation"], "cão")

        database.save_flashcard("en", "A1", "run", "correr (meu card)")
        self.assertEqual(dictionary.lookup_personal("en", "run"), "correr (meu card)")

    def test_seed_expands_to_40_and_migration_preserves_progress(self):
        module = self._first_module()
        database.update_module_progress(
            module["id"],
            score=100,
            status="completed",
            xp_awarded=100,
        )
        database.init_db()

        connection = database.get_connection()
        counts = {
            row["language"]: row["n"]
            for row in connection.execute(
                "SELECT language, COUNT(*) AS n FROM curriculum_modules GROUP BY language"
            ).fetchall()
        }
        units = connection.execute(
            """SELECT COUNT(DISTINCT unit) AS n FROM curriculum_modules
               WHERE language = 'en' AND unit != ''"""
        ).fetchone()["n"]
        technique = connection.execute(
            "SELECT unit, theme FROM curriculum_modules WHERE id = ?", (module["id"],)
        ).fetchone()
        kept = connection.execute(
            "SELECT status, score, xp_awarded FROM curriculum_modules WHERE id = ?",
            (module["id"],),
        ).fetchone()
        connection.close()

        self.assertEqual(counts["en"], 40)
        self.assertEqual(counts["es"], 40)
        self.assertGreaterEqual(units, 10)
        self.assertTrue(technique["unit"])
        self.assertTrue(technique["theme"])
        self.assertEqual(kept["status"], "completed")
        self.assertEqual(kept["score"], 100)
        self.assertEqual(kept["xp_awarded"], 100)

    def test_video_catalog_covers_both_languages(self):
        import json

        with open("app/videos_seed.json", encoding="utf-8") as handle:
            catalog = json.load(handle)
        for lang in ("en", "es"):
            videos = catalog[lang]
            self.assertGreaterEqual(len(videos), 5)
            for video in videos:
                self.assertTrue(video["title"])
                self.assertTrue(video["channel"])
                self.assertTrue(video["url"].startswith("https://"))
                self.assertTrue(video["levels"])
                self.assertTrue(video["themes"])


if __name__ == "__main__":
    unittest.main()
