import json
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
from app.config import Settings  # noqa: E402
from app.modules.flashcards.domain import apply_grade  # noqa: E402
from app.modules.flashcards.service import FlashcardService  # noqa: E402
from app.modules.lessons import domain as lessons_domain  # noqa: E402
from app.platform.ai.client import OllamaJsonClient  # noqa: E402
from app.shared.errors import DuplicateFlashcardError, NotFoundError  # noqa: E402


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
        expected_keys = {str(index) for index in range(1, 41)}
        for lang in ("en", "es"):
            self.assertEqual(set(seed[lang]), expected_keys)
            for board in seed[lang].values():
                self.assertEqual(board.get("source"), "authored-v1")
                self.assertEqual(engine.validate_board(board, lang), [])
        module = self._first_module()
        snapshot = database.get_lesson_snapshot(module["id"])
        self.assertIsNotNone(snapshot["board"])
        self.assertIn(snapshot["board"].get("source"), ("static-v1", "authored-v1"))

    def test_build_lessons_seed_protects_authored_and_pregenerated_entries(self):
        from scripts import build_lessons_seed

        path = os.path.join(self._tmp.name, "seed.json")
        payload = {
            "en": {
                "1": {"source": "authored-v1", "title": "Authored"},
                "2": {"source": "static-v1", "title": "Static"},
                "3": {"source": "ai-pregenerated-v1", "title": "AI"},
            },
            "es": {},
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        protected = build_lessons_seed.load_protected(build_lessons_seed.Path(path))
        self.assertEqual(set(protected["en"]), {"1", "3"})
        self.assertEqual(protected["en"]["1"]["title"], "Authored")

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

    def test_build_dictionary_is_atomic_and_preserves_previous_db_on_error(self):
        db_path = os.path.join(self._tmp.name, "atomic-dictionary.db")
        with open(db_path, "wb") as handle:
            handle.write(b"previous-version")
        missing = os.path.join(self._tmp.name, "missing.jsonl")
        with self.assertRaises(FileNotFoundError):
            dictionary.build_dictionary_db([missing], db_path)
        with open(db_path, "rb") as handle:
            self.assertEqual(handle.read(), b"previous-version")
        leftovers = [
            name for name in os.listdir(self._tmp.name)
            if name.startswith(".atomic-dictionary.db.") and name.endswith(".tmp")
        ]
        self.assertEqual(leftovers, [])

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


class RefactoredArchitecturePureTests(unittest.TestCase):
    def test_settings_from_env(self):
        previous = os.environ.get("STUDY_DB_PATH")
        os.environ["STUDY_DB_PATH"] = "somewhere-study.db"
        try:
            settings = Settings.from_env()
        finally:
            if previous is None:
                os.environ.pop("STUDY_DB_PATH", None)
            else:
                os.environ["STUDY_DB_PATH"] = previous
        self.assertTrue(str(settings.db_path).endswith("somewhere-study.db"))
        self.assertEqual(Settings().ollama_model, "meu-tutor")

    def test_srs_domain_transitions(self):
        from datetime import datetime, timedelta

        now = datetime(2026, 1, 1, 12, 0, 0)
        again = apply_grade(6.0, 2.5, 3, "again", now)
        self.assertEqual((again.reps, again.interval_days, again.mastered_delta), (0, 0, None))
        self.assertEqual(again.due_at, now + timedelta(minutes=10))

        hard = apply_grade(0, 2.5, 0, "hard", now)
        self.assertEqual(hard.reps, 1)
        self.assertEqual(hard.interval_days, 1.2)

        good_new = apply_grade(0, 2.5, 0, "good", now)
        self.assertEqual((good_new.reps, good_new.interval_days), (1, 1.0))

        good_old = apply_grade(2.0, 2.5, 2, "good", now)
        self.assertEqual(good_old.interval_days, 5.0)

        with self.assertRaises(ValueError):
            apply_grade(0, 2.5, 0, "nope", now)

    def test_lesson_domain_rules(self):
        results = lessons_domain.record_result([], 0, "correct", "x")
        results = lessons_domain.record_result(results, 0, "wrong", "y")
        self.assertEqual(results[0]["status"], "correct")
        self.assertEqual(lessons_domain.compute_score(results, 2), 50)
        self.assertFalse(lessons_domain.is_lesson_complete(results, 2))
        results = lessons_domain.record_result(results, 1, "revealed", "z")
        self.assertTrue(lessons_domain.is_lesson_complete(results, 2))
        self.assertEqual(lessons_domain.xp_award(50, False, 0), (40, 40))
        self.assertEqual(lessons_domain.xp_award(100, True, 40), (100, 60))

    def test_ollama_client_retries_invalid_json(self):
        class FakeMessage:
            def __init__(self, content):
                self.content = content

        class FakeResponse:
            def __init__(self, content):
                self.message = FakeMessage(content)

        class FakeClient:
            def __init__(self):
                self.calls = 0

            def chat(self, **kwargs):
                self.calls += 1
                return FakeResponse("not-json" if self.calls == 1 else '{"ok": true}')

        fake = FakeClient()
        client = OllamaJsonClient(model="fake-model", client=fake)
        self.assertEqual(client.chat_json([{"role": "user", "content": "hi"}], {}, 0.2), {"ok": True})
        self.assertEqual(fake.calls, 2)


class RefactoredFlashcardsApiTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._prev_db_path = database.DB_PATH
        database.DB_PATH = os.path.join(self._tmp.name, "study.db")
        database.LESSONS_CACHE = None
        database.init_db()
        self.service = FlashcardService()

    def tearDown(self):
        database.DB_PATH = self._prev_db_path
        self._tmp.cleanup()

    def test_service_crud_and_domain_errors(self):
        self.assertTrue(self.service.create("en", "A1", "hello", "olá", "Greet"))
        cards = self.service.list("en")
        card_id = cards[0]["id"]
        updated = self.service.update(card_id, "hello", "oi", "Greet", "A1")
        self.assertEqual(updated["translation"], "oi")
        self.service.create("en", "A1", "bye", "tchau")
        with self.assertRaises(DuplicateFlashcardError):
            self.service.update(card_id, "bye", "oi")
        with self.assertRaises(NotFoundError):
            self.service.delete(999999)
        self.service.grade(card_id, "good")
        self.service.delete(card_id)

    def test_router_status_codes(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from app.bootstrap import build_container
        from app.modules.flashcards.api import router as flashcards_router

        api = FastAPI()
        api.state.container = build_container(Settings(db_path=self._tmp.name))
        api.include_router(flashcards_router)
        client = TestClient(api, raise_server_exceptions=False)

        created = client.post("/api/flashcards", json={
            "lang": "en", "level": "A1", "term": "hello", "translation": "olá",
        })
        self.assertEqual(created.status_code, 200)
        card_id = client.get("/api/flashcards/en").json()["cards"][0]["id"]

        duplicate = client.put(f"/api/flashcards/{card_id}", json={
            "term": "hello", "translation": "oi",
        })
        # Mesmo card: sem colisão, deve funcionar.
        self.assertEqual(duplicate.status_code, 200)

        client.post("/api/flashcards", json={
            "lang": "en", "level": "A1", "term": "bye", "translation": "tchau",
        })
        conflict = client.put(f"/api/flashcards/{card_id}", json={
            "term": "bye", "translation": "oi",
        })
        self.assertEqual(conflict.status_code, 409)

        missing = client.put("/api/flashcards/999999", json={
            "term": "x", "translation": "y",
        })
        self.assertEqual(missing.status_code, 404)

        invalid_lang = client.post("/api/flashcards", json={
            "lang": "xx", "level": "A1", "term": "x", "translation": "y",
        })
        self.assertEqual(invalid_lang.status_code, 400)


class RefactoredPhase2Tests(unittest.TestCase):
    """DB-1/DB-2 e Engine-1: UoW, repositório SQLite, schemas e domínio puro de validação."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._prev_db_path = database.DB_PATH
        database.DB_PATH = os.path.join(self._tmp.name, "study.db")
        database.LESSONS_CACHE = None
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self._prev_db_path
        self._tmp.cleanup()

    def test_unit_of_work_commits_and_rolls_back(self):
        from app.platform.db import unit_of_work
        from app.platform.db.connection import connect

        path = os.path.join(self._tmp.name, "uow.db")
        conn = connect(path)
        conn.execute("CREATE TABLE items (name TEXT)")
        conn.commit()
        conn.close()

        with unit_of_work(lambda: path) as conn:
            conn.execute("INSERT INTO items VALUES ('committed')")

        with self.assertRaises(RuntimeError):
            with unit_of_work(lambda: path) as conn:
                conn.execute("INSERT INTO items VALUES ('rolled-back')")
                raise RuntimeError("boom")

        conn = connect(path)
        rows = [row[0] for row in conn.execute("SELECT name FROM items ORDER BY name")]
        conn.close()
        self.assertEqual(rows, ["committed"])

    def test_sqlite_flashcard_repository_crud_grade_and_lookup(self):
        from datetime import datetime

        from app.modules.flashcards.repository import SQLiteFlashcardRepository

        repo = SQLiteFlashcardRepository(lambda: database.DB_PATH)
        self.assertTrue(repo.create_if_absent("en", "A1", "hello", "olá", "Greet"))
        # Duplicado case-insensitive não cria de novo.
        self.assertFalse(repo.create_if_absent("en", "A1", "HELLO", "oi"))

        card = repo.find_by_term("en", "  HELLO  ")
        self.assertIsNotNone(card)
        self.assertEqual(card.translation, "olá")
        self.assertIsNone(repo.find_by_term("en", "absent-term"))
        self.assertIsNone(repo.find_by_term("en", ""))

        result = apply_grade(0, 2.5, 0, "good", datetime(2026, 1, 1, 12, 0, 0))
        self.assertTrue(repo.save_grade(card.id, result))
        graded = repo.get_by_id(card.id)
        self.assertEqual((graded.reps, graded.interval_days), (1, 1.0))

        self.assertTrue(repo.increment_mastered(card.id))
        self.assertEqual(repo.get_by_id(card.id).mastered_count, graded.mastered_count + 1)
        self.assertFalse(repo.save_grade(999999, result))

        self.assertTrue(repo.delete(card.id))
        self.assertFalse(repo.delete(card.id))
        self.assertIsNone(repo.get_by_id(card.id))

    def test_schemas_live_in_modules_and_engine_reexports_same_classes(self):
        from pydantic import ValidationError

        from app.modules.dictionary.schemas import TranslationResult
        from app.modules.lessons.schemas import LessonActivity, LessonBoard

        self.assertIs(engine.LessonBoard, LessonBoard)
        self.assertIs(engine.LessonActivity, LessonActivity)
        self.assertIs(engine.TranslationResult, TranslationResult)

        board = LessonBoard(
            title=THEORY["title"],
            explanation_pt=THEORY["explanation_pt"],
            examples=THEORY["examples"],
            common_pitfall_pt=THEORY["common_pitfall_pt"],
            activities=[{
                "kind": "fill_blank", "phase": "practice", "prompt": "I ___ a developer.",
                "instruction_pt": "Complete.", "answer": "am",
                "hint_pt": "Verbo to be.", "explanation_pt": "am = eu sou.",
            }],
        )
        self.assertEqual(board.activities[0].kind, "fill_blank")
        self.assertEqual(board.consolidation_prompt, "")

        with self.assertRaises(ValidationError):
            LessonActivity(kind="bogus", phase="practice", prompt="x",
                           instruction_pt="x", answer="y")

    def test_lesson_validation_is_pure_domain_and_engine_reexports_it(self):
        # Engine-1b: fonte única no domínio; o motor só re-exporta (strangler).
        self.assertIs(engine.validate_board, lessons_domain.validate_board)
        self.assertIs(engine.sanitize_board, lessons_domain.sanitize_board)
        self.assertIs(engine._validate_activities, lessons_domain.validate_activities)
        self.assertIs(engine._postprocess_activities, lessons_domain.postprocess_activities)
        self.assertIs(engine._shuffle_tokens, lessons_domain.shuffle_tokens)

        activities = engine._postprocess_activities(
            engine._fallback_activities(THEORY, MODULE), MODULE["id"]
        )
        self.assertEqual(lessons_domain.validate_activities(activities, "en"), [])

        broken = [dict(activity) for activity in activities]
        broken[0]["kind"] = "translate"
        errors = lessons_domain.validate_activities(broken, "en")
        self.assertTrue(any("deve ser do tipo" in error for error in errors))

        board = {
            "title": THEORY["title"],
            "explanation_pt": THEORY["explanation_pt"],
            "common_pitfall_pt": THEORY["common_pitfall_pt"],
            "examples": THEORY["examples"],
            "activities": activities,
        }
        self.assertEqual(lessons_domain.validate_board(board, "en"), [])
        self.assertEqual(lessons_domain.validate_theory(THEORY), [])

        shuffled = lessons_domain.shuffle_tokens("I am a developer", 7)
        self.assertEqual(sorted(shuffled), ["I", "a", "am", "developer"])


class TranslationModeTests(unittest.TestCase):
    """Modo Tradução: rotas /api/translation/* (engine mockado) + prompts."""

    def setUp(self):
        import app.main as main_module

        self._main = main_module
        self._tmp = tempfile.TemporaryDirectory()
        self._prev_db_path = database.DB_PATH
        database.DB_PATH = os.path.join(self._tmp.name, "study.db")
        database.LESSONS_CACHE = None
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self._prev_db_path
        self._tmp.cleanup()

    def _client(self):
        from fastapi.testclient import TestClient

        return TestClient(self._main.app, raise_server_exceptions=False)

    def test_generate_route_uses_engine_with_level_and_direction(self):
        from app.modules.translation.schemas import TranslationExercise

        exercise = TranslationExercise(title="Trip", source_text="I traveled to Madrid.")
        with patch.object(
            self._main, "generate_translation_exercise", return_value=exercise
        ) as mock_generate:
            response = self._client().post(
                "/api/translation/generate",
                json={"lang": "en", "direction": "to_pt", "topic": "travel"},
            )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["exercise"]["source_text"], "I traveled to Madrid.")
        self.assertEqual(payload["direction"], "to_pt")
        args = mock_generate.call_args.args
        self.assertEqual((args[0], args[2], args[3]), ("en", "to_pt", "travel"))

    def test_check_route_logs_mistake_when_not_equivalent(self):
        from app.modules.translation.schemas import TranslationEvaluation

        evaluation = TranslationEvaluation(
            equivalent=False,
            corrected_translation="Eu viajei para Madri.",
            explanation_pt="Use 'para' com destinos.",
            grammar_topic="prepositions",
        )
        with patch.object(self._main, "evaluate_translation", return_value=evaluation):
            response = self._client().post(
                "/api/translation/check",
                json={
                    "lang": "en", "direction": "to_pt",
                    "source_text": "I traveled to Madrid.",
                    "user_translation": "Eu viajei a Madri ontem.",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["evaluation"]["equivalent"])
        self.assertTrue(database.get_review_items("en"))

    def test_check_route_accepts_equivalent_translation(self):
        from app.modules.translation.schemas import TranslationEvaluation

        evaluation = TranslationEvaluation(
            equivalent=True,
            corrected_translation="Eu viajei para Madri.",
            explanation_pt="Tradução equivalente.",
            grammar_topic="",
        )
        with patch.object(self._main, "evaluate_translation", return_value=evaluation):
            response = self._client().post(
                "/api/translation/check",
                json={
                    "lang": "en", "direction": "to_pt",
                    "source_text": "I traveled to Madrid.",
                    "user_translation": "Eu viajei para Madri.",
                },
            )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["evaluation"]["equivalent"])
        self.assertFalse(database.get_review_items("en"))

    def test_translation_routes_validate_input(self):
        client = self._client()
        self.assertEqual(
            client.post("/api/translation/generate", json={"lang": "xx"}).status_code, 400
        )
        self.assertEqual(
            client.post(
                "/api/translation/generate", json={"lang": "en", "direction": "sideways"}
            ).status_code,
            400,
        )
        self.assertEqual(
            client.post(
                "/api/translation/check",
                json={"lang": "en", "source_text": "Hello.", "user_translation": "  "},
            ).status_code,
            400,
        )
        self.assertEqual(
            client.post(
                "/api/translation/check",
                json={"lang": "en", "source_text": "", "user_translation": "Olá."},
            ).status_code,
            400,
        )

    def test_engine_prompts_follow_direction(self):
        from app.modules.translation.schemas import (
            TranslationEvaluation,
            TranslationExercise,
        )

        with patch.object(
            engine, "_ollama_json", return_value={"title": "T", "source_text": "Olá."}
        ) as mock_json:
            exercise = engine.generate_translation_exercise("en", "A1", "to_target", "")
        self.assertIsInstance(exercise, TranslationExercise)
        prompt = mock_json.call_args.args[0][0]["content"]
        self.assertIn("Brazilian Portuguese", prompt)
        self.assertIn("A1", prompt)

        with patch.object(
            engine,
            "_ollama_json",
            return_value={
                "equivalent": True,
                "corrected_translation": "Eu viajei para Madri.",
                "explanation_pt": "Equivalente.",
                "grammar_topic": "",
            },
        ) as mock_json:
            evaluation = engine.evaluate_translation(
                "en", "A1", "to_pt", "I traveled to Madrid.", "Eu viajei para Madri."
            )
        self.assertIsInstance(evaluation, TranslationEvaluation)
        self.assertTrue(evaluation.equivalent)
        prompt = mock_json.call_args.args[0][0]["content"]
        self.assertIn("I traveled to Madrid.", prompt)


class WritingModeTests(unittest.TestCase):
    """Modo Escrita: XP persistido, erro de validação e um erro por envio."""

    def setUp(self):
        import app.main as main_module

        self._main = main_module
        self._tmp = tempfile.TemporaryDirectory()
        self._prev_db_path = database.DB_PATH
        database.DB_PATH = os.path.join(self._tmp.name, "study.db")
        database.LESSONS_CACHE = None
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self._prev_db_path
        self._tmp.cleanup()

    def _client(self):
        from fastapi.testclient import TestClient

        return TestClient(self._main.app, raise_server_exceptions=False)

    @staticmethod
    def _evaluation(corrections=None):
        from app.modules.writing.schemas import WritingCorrection, WritingEvaluation

        return WritingEvaluation(
            corrected_text="I have a dog.",
            overall_feedback_pt="Bom texto.",
            strengths=["Clareza"],
            corrections=corrections or [],
            next_step_pt="Revise o present simple.",
            grammar_topic="present simple" if corrections else "",
        )

    def test_check_clean_text_persists_xp(self):
        with patch.object(self._main, "evaluate_writing", return_value=self._evaluation()):
            response = self._client().post(
                "/api/writing/check",
                json={"lang": "en", "topic": "pets", "text": "I have a dog."},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(database.get_student_progress("en")["xp"], 5)

    def test_check_logs_only_one_mistake_per_submission(self):
        from app.modules.writing.schemas import WritingCorrection

        corrections = [
            WritingCorrection(
                original="I has", suggestion="I have", explanation_pt="Use have com I."
            ),
            WritingCorrection(
                original="a dogs", suggestion="a dog", explanation_pt="Singular."
            ),
        ]
        with patch.object(
            self._main, "evaluate_writing", return_value=self._evaluation(corrections)
        ):
            response = self._client().post(
                "/api/writing/check",
                json={"lang": "en", "topic": "pets", "text": "I has a dogs."},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(database.get_review_items("en")), 1)
        self.assertEqual(database.get_student_progress("en")["xp"], 0)

    def test_tts_validates_text_and_reports_unavailable_voice(self):
        client = self._client()
        self.assertEqual(
            client.post("/api/tts", json={"lang": "en", "text": "  "}).status_code, 400
        )
        with patch.object(self._main, "synthesize_base64_wav", return_value=""):
            response = client.post("/api/tts", json={"lang": "en", "text": "Hello"})
        self.assertEqual(response.status_code, 503)


class LessonPayloadEnrichmentTests(unittest.TestCase):
    """Respostas já respondidas recebem gabarito; as futuras continuam ocultas."""

    def setUp(self):
        import app.main as main_module

        self._main = main_module
        self._tmp = tempfile.TemporaryDirectory()
        self._prev_db_path = database.DB_PATH
        database.DB_PATH = os.path.join(self._tmp.name, "study.db")
        database.LESSONS_CACHE = None
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self._prev_db_path
        self._tmp.cleanup()

    def test_payload_enriches_only_answered_results(self):
        snapshot = {
            "module": {
                "id": 1, "language": "en", "level": "B1", "status": "in_progress",
                "score": 50, "activity_index": 1,
            },
            "board": {
                "title": "Lesson",
                "activities": [
                    {
                        "kind": "fill_blank", "phase": "practice", "prompt": "I ___ a dev.",
                        "instruction_pt": "Complete.", "answer": "am",
                        "explanation_pt": "am = sou.",
                    },
                    {
                        "kind": "fill_blank", "phase": "practice", "prompt": "She ___ a teacher.",
                        "instruction_pt": "Complete.", "answer": "is",
                        "explanation_pt": "is = é.",
                    },
                ],
            },
            "progress": {
                "activity_index": 1,
                "activity_results": [
                    {"index": 0, "status": "correct", "answer": "am"},
                ],
                "total": 2,
                "correct": 1,
                "score": 50,
            },
        }
        with patch.object(self._main, "get_lesson_snapshot", return_value=snapshot):
            payload = self._main._lesson_payload(1)
        result = payload["progress"]["activity_results"][0]
        self.assertEqual(result["correct_answer"], "am")
        self.assertEqual(result["explanation_pt"], "am = sou.")
        self.assertNotIn("answer", payload["board"]["activities"][0])


class TodayDashboardTests(unittest.TestCase):
    """Hoje: eventos de estudo, streak, meta diária e plano do dia."""

    def setUp(self):
        import app.main as main_module

        self._main = main_module
        self._tmp = tempfile.TemporaryDirectory()
        self._prev_db_path = database.DB_PATH
        database.DB_PATH = os.path.join(self._tmp.name, "study.db")
        database.LESSONS_CACHE = None
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self._prev_db_path
        self._tmp.cleanup()

    @staticmethod
    def _days_ago(days: int) -> str:
        from datetime import datetime, timedelta

        return (datetime.now() - timedelta(days=days)).isoformat()

    def test_streak_counts_consecutive_days_ending_today(self):
        for days_ago in (2, 1, 0, 0):
            database.record_study_event(
                "en", "chat_turn", created_at=self._days_ago(days_ago)
            )
        dashboard = database.get_today_dashboard("en")
        self.assertEqual(dashboard["streak_days"], 3)
        self.assertTrue(dashboard["studied_today"])
        self.assertEqual(dashboard["today"]["events"], 2)
        self.assertEqual(dashboard["today"]["by_kind"], {"chat_turn": 2})
        self.assertEqual(dashboard["daily_goal"], database.DAILY_ACTION_GOAL)

    def test_streak_stays_alive_from_yesterday_but_breaks_after_gap(self):
        database.record_study_event("en", "chat_turn", created_at=self._days_ago(1))
        dashboard = database.get_today_dashboard("en")
        self.assertEqual(dashboard["streak_days"], 1)
        self.assertFalse(dashboard["studied_today"])

        database.record_study_event("es", "chat_turn", created_at=self._days_ago(3))
        self.assertEqual(database.get_today_dashboard("es")["streak_days"], 0)

    def test_record_study_event_ignores_empty_lang_or_kind(self):
        database.record_study_event("", "chat_turn")
        database.record_study_event("en", "")
        self.assertEqual(database.get_today_dashboard("en")["today"]["events"], 0)

    def test_plan_includes_lesson_due_cards_mistakes_and_suggestions(self):
        database.save_flashcard("en", "B1", "hello", "olá")
        database.log_mistake(
            "en", "B1", "I has a car", True, "I have a car",
            "subject-verb agreement", "Use 'have' com I.",
        )
        dashboard = database.get_today_dashboard("en")
        self.assertGreaterEqual(dashboard["due_flashcards"], 1)
        self.assertGreaterEqual(dashboard["pending_mistakes"], 1)
        plan_types = {item["type"] for item in dashboard["plan"]}
        self.assertTrue(
            {"review_flashcards", "review_mistakes", "translation", "reading", "writing", "chat"}
            <= plan_types
        )
        self.assertIn("continue_lesson", plan_types)
        lesson_item = next(
            item for item in dashboard["plan"] if item["type"] == "continue_lesson"
        )
        self.assertTrue(lesson_item["module_id"])

    def test_today_route_returns_dashboard_and_validates_lang(self):
        from fastapi.testclient import TestClient

        with TestClient(self._main.app, raise_server_exceptions=False) as client:
            response = client.get("/api/today/en")
            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertIn("streak_days", payload)
            self.assertIn("plan", payload)
            self.assertEqual(client.get("/api/today/xx").status_code, 400)


if __name__ == "__main__":
    unittest.main()
