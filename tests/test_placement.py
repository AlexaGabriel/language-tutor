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
from app.modules.placement import domain  # noqa: E402
from app.modules.placement.schemas import PlacementWritingEvaluation  # noqa: E402
from app.modules.placement.service import PlacementService, judge_writing, load_seed  # noqa: E402
from app.shared.errors import ValidationAppError  # noqa: E402


def _per_level(correct_by_level):
    return {
        level: {"correct": correct, "total": 6, "pct": round(100 * correct / 6)}
        for level, correct in correct_by_level.items()
    }


class PlacementSeedTests(unittest.TestCase):
    def test_seed_is_valid_and_covers_blueprint(self):
        seed = load_seed()
        self.assertEqual(domain.validate_seed(seed), [])
        self.assertEqual(seed["languages"], ["en", "es"])
        self.assertEqual(len(seed["questions"]), 120)
        for lang in ("en", "es"):
            self.assertEqual(sum(1 for q in seed["questions"] if q["lang"] == lang), 60)
            self.assertGreaterEqual(
                sum(1 for p in seed["writing_prompts"] if p.get("lang", "en") == lang), 3
            )
        self.assertGreaterEqual(len(seed["writing_prompts"]), 6)

    def test_plan_test_shape_for_both_languages(self):
        questions = load_seed()["questions"]
        for lang in ("en", "es"):
            drawn = domain.plan_test(questions, lang=lang)
            self.assertEqual(len(drawn), 30)
            self.assertTrue(all(item["lang"] == lang for item in drawn))
            for level in domain.LEVEL_ORDER:
                subset = [item for item in drawn if item["level"] == level]
                self.assertEqual(len(subset), 6, level)
                by_skill = {skill: sum(1 for item in subset if item["skill"] == skill)
                            for skill in domain.SKILLS}
                self.assertEqual(by_skill, {"grammar": 2, "vocab": 2, "reading": 1, "listening": 1})

    def test_rejects_unknown_language_and_malformed_seed(self):
        with self.assertRaises(ValidationAppError):
            PlacementService(tts_fn=lambda *a: "").start_test("fr")
        seed = load_seed()
        broken = {
            "languages": ["en"],
            "questions": [dict(seed["questions"][0])],
            "writing_prompts": [],
        }
        errors = domain.validate_seed(broken)
        self.assertTrue(any("banco insuficiente" in error for error in errors))
        self.assertTrue(any("writing_prompts" in error for error in errors))


class PlacementScoringTests(unittest.TestCase):
    def test_clear_b1_profile(self):
        estimate = domain.estimate_level(_per_level(
            {"A1": 6, "A2": 5, "B1": 4, "B2": 2, "C1": 1}))
        self.assertEqual(estimate["estimated_level"], "B1")
        # 4/6 no nível estimado: domina, mas sem margem para "alta".
        self.assertIsNone(estimate["borderline_next"])
        self.assertEqual(estimate["confidence"], "média")

    def test_borderline_profile(self):
        estimate = domain.estimate_level(_per_level(
            {"A1": 6, "A2": 6, "B1": 4, "B2": 3, "C1": 1}))
        self.assertEqual(estimate["estimated_level"], "B1")
        self.assertEqual(estimate["borderline_next"], "B2")
        self.assertEqual(estimate["confidence"], "média")

    def test_irregular_profile_downgrades_and_lowers_confidence(self):
        estimate = domain.estimate_level(_per_level(
            {"A1": 2, "A2": 5, "B1": 5, "B2": 4, "C1": 0}))
        self.assertEqual(estimate["estimated_level"], "B1")  # candidato B2 rebaixado 1 nível
        self.assertTrue(estimate["irregular"])
        self.assertEqual(estimate["confidence"], "baixa")

    def test_floor_and_ceiling(self):
        floor = domain.estimate_level(_per_level(
            {"A1": 1, "A2": 0, "B1": 0, "B2": 0, "C1": 0}))
        self.assertEqual(floor["estimated_level"], "A1")
        self.assertTrue(floor["below_floor"])

        ceiling = domain.estimate_level(_per_level(
            {"A1": 6, "A2": 6, "B1": 6, "B2": 6, "C1": 5}))
        self.assertEqual(ceiling["estimated_level"], "C1")
        self.assertTrue(ceiling["at_ceiling"])

    def test_writing_divergence_only_lowers_confidence(self):
        stats = _per_level({"A1": 6, "A2": 6, "B1": 6, "B2": 6, "C1": 1})
        estimate = domain.estimate_level(stats, writing_level="A1")
        self.assertEqual(estimate["estimated_level"], "B2")
        self.assertTrue(estimate["writing_divergent"])
        self.assertEqual(estimate["confidence"], "baixa")

    def test_topic_stats_strengths_and_weaknesses(self):
        items = [
            {"topic_key": "t1", "topic_label_pt": "T1", "correct": True},
            {"topic_key": "t1", "topic_label_pt": "T1", "correct": True},
            {"topic_key": "t2", "topic_label_pt": "T2", "correct": False},
            {"topic_key": "t2", "topic_label_pt": "T2", "correct": False},
            {"topic_key": "t2", "topic_label_pt": "T2", "correct": True},
        ]
        strengths, weaknesses = domain.topic_stats(items)
        self.assertEqual([item["topic_key"] for item in strengths], ["t1"])
        self.assertEqual([item["topic_key"] for item in weaknesses], ["t2"])


class PlacementApiTests(unittest.TestCase):
    def setUp(self):
        import app.main as main_module
        from app.modules.placement import service as placement_service

        self._main = main_module
        placement_service._audio_cache.clear()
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

    def test_start_does_not_leak_answers_and_shape_is_stable(self):
        from unittest.mock import MagicMock

        tts_mock = MagicMock(return_value="AAAA")
        with patch(
            "app.modules.placement.service._default_tts", tts_mock
        ):
            response = self._client().post("/api/placement/start", json={"lang": "en"})
        # O áudio é sob demanda: o /start não sintetiza nada (não trava o início).
        tts_mock.assert_not_called()
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("attempt_id", payload)
        self.assertEqual(len(payload["questions"]), 30)
        self.assertEqual(payload["writing_prompt"]["id"], payload["writing_prompt"]["id"])

        raw = response.text
        for forbidden in (
            '"answer"', '"explanation_pt"', '"audio_text"', '"audio_base64"',
            '"level": "A1"', '"topic_key"',
        ):
            self.assertNotIn(forbidden, raw)

        seed_by_id = {item["id"]: item for item in load_seed()["questions"]}
        for question in payload["questions"]:
            self.assertEqual(len(question["options"]), 4)
            if question["kind"] == "listening":
                self.assertTrue(question["has_audio"])
                self.assertNotIn("audio_base64", question)
                self.assertNotIn("audio_text", question)
            # Opções sorteadas são exatamente as do banco para o item.
            self.assertEqual(
                sorted(question["options"]),
                sorted(seed_by_id[question["id"]]["options"]),
            )

    def test_start_supports_spanish(self):
        response = self._client().post("/api/placement/start", json={"lang": "es"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["lang"], "es")
        self.assertEqual(len(payload["questions"]), 30)
        self.assertEqual(payload["writing_prompt"]["lang"], "es")
        self.assertTrue(payload["writing_prompt"]["prompt_target"])
        self.assertTrue(all(q["id"].startswith("es-") for q in payload["questions"]))
        self.assertNotIn('"answer"', response.text)

    def test_unsupported_language_is_rejected(self):
        response = self._client().post("/api/placement/start", json={"lang": "fr"})
        self.assertEqual(response.status_code, 400)

    def test_submit_scores_and_saves_history(self):
        client = self._client()
        start = client.post("/api/placement/start", json={"lang": "en"}).json()

        seed_by_id = {item["id"]: item for item in load_seed()["questions"]}
        answers = [
            {"id": question["id"], "answer": seed_by_id[question["id"]]["answer"]}
            for question in start["questions"]
        ]
        fake_eval = PlacementWritingEvaluation(
            level="C1",
            task_score=5,
            grammar_score=5,
            vocabulary_score=5,
            coherence_score=5,
            explanation_pt="Texto excelente.",
            corrected_excerpt="I really enjoyed the trip.",
        )
        with patch(
            "app.modules.placement.service.judge_writing", return_value=fake_eval
        ):
            response = client.post("/api/placement/submit", json={
                "lang": "en",
                "attempt_id": start["attempt_id"],
                "answers": answers,
                "writing_prompt_id": start["writing_prompt"]["id"],
                "writing": "I really enjoyed the trip last year with my family.",
            })
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["estimated_level"], "C1")
        self.assertEqual(payload["writing"]["evaluation"]["level"], "C1")
        self.assertTrue(all(item["correct"] for item in payload["items"]))

        # Segunda submissão da mesma tentativa é recusada.
        again = client.post("/api/placement/submit", json={
            "lang": "en", "attempt_id": start["attempt_id"], "answers": answers,
            "writing_prompt_id": "", "writing": "",
        })
        self.assertEqual(again.status_code, 400)

        history = client.get("/api/placement/history/en")
        self.assertEqual(history.status_code, 200)
        attempts = history.json()["attempts"]
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0]["estimated_level"], "C1")

    def test_submit_spanish_scores_and_judges_in_spanish(self):
        client = self._client()
        start = client.post("/api/placement/start", json={"lang": "es"}).json()
        seed_by_id = {item["id"]: item for item in load_seed()["questions"]}
        answers = [
            {"id": question["id"], "answer": seed_by_id[question["id"]]["answer"]}
            for question in start["questions"]
        ]
        fake_eval = PlacementWritingEvaluation(
            level="B1",
            task_score=4,
            grammar_score=4,
            vocabulary_score=4,
            coherence_score=4,
            explanation_pt="Bom texto.",
            corrected_excerpt="Me gustó mucho el viaje.",
        )
        with patch(
            "app.modules.placement.service.judge_writing", return_value=fake_eval
        ) as judge:
            response = client.post("/api/placement/submit", json={
                "lang": "es",
                "attempt_id": start["attempt_id"],
                "answers": answers,
                "writing_prompt_id": start["writing_prompt"]["id"],
                "writing": "Me gusto mucho el viaje con mi familia.",
            })
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(all(item["correct"] for item in payload["items"]))
        self.assertEqual(payload["writing"]["evaluation"]["level"], "B1")
        judge.assert_called_once()
        args = judge.call_args.args
        self.assertEqual(args[0], start["writing_prompt"]["prompt_target"])
        self.assertEqual(args[2], "es")
        history = client.get("/api/placement/history/es")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json()["attempts"]), 1)

    def test_judge_writing_prompt_mentions_target_language_and_prompt(self):
        captured = {}

        class FakeClient:
            def chat_json(self, messages, schema, temperature):
                captured["prompt"] = messages[0]["content"]
                return {
                    "level": "B1",
                    "task_score": 4,
                    "grammar_score": 4,
                    "vocabulary_score": 4,
                    "coherence_score": 4,
                    "explanation_pt": "Bom trabalho.",
                    "corrected_excerpt": "Me gustó el viaje.",
                }

        with patch("app.platform.ai.client.default_client", return_value=FakeClient()):
            evaluation = judge_writing("Cuéntame sobre tu último viaje.", "Me gusto el viaje.", "es")
        self.assertIn("Spanish", captured["prompt"])
        self.assertIn("Cuéntame sobre tu último viaje.", captured["prompt"])
        self.assertIn("in Spanish", captured["prompt"])
        self.assertEqual(evaluation.level, "B1")

    def test_submit_rejects_unknown_question_and_missing_attempt(self):
        client = self._client()
        missing = client.post("/api/placement/submit", json={
            "lang": "en", "attempt_id": 999999, "answers": [], "writing": "",
        })
        self.assertEqual(missing.status_code, 404)

        start = client.post("/api/placement/start", json={"lang": "en"}).json()
        bad = client.post("/api/placement/submit", json={
            "lang": "en",
            "attempt_id": start["attempt_id"],
            "answers": [{"id": "en-a1-g1", "answer": "is"}],  # pode não estar sorteada
            "writing": "",
        })
        # Se a pergunta estava sorteada, o envio é válido; senão, 400.
        if bad.status_code == 200:
            drawn_ids = {q["id"] for q in start["questions"]}
            self.assertIn("en-a1-g1", drawn_ids)
        else:
            self.assertEqual(bad.status_code, 400)

    def test_audio_on_demand_with_cache_and_validation(self):
        calls = []

        def fake_tts(text, lang, level):
            calls.append(text)
            return "QUJD"

        service = PlacementService(tts_fn=fake_tts)
        payload = service.start_test("en")
        self.assertEqual(calls, [])  # /start não sintetiza nada

        listening = next(q for q in payload["questions"] if q["kind"] == "listening")
        reading = next(q for q in payload["questions"] if q["kind"] == "reading")

        audio = service.question_audio("en", payload["attempt_id"], listening["id"])
        self.assertEqual(audio["audio_base64"], "QUJD")
        self.assertEqual(len(calls), 1)

        again = service.question_audio("en", payload["attempt_id"], listening["id"])
        self.assertEqual(again["audio_base64"], "QUJD")
        self.assertEqual(len(calls), 1)  # cache: não sintetiza de novo

        with self.assertRaises(ValidationAppError):
            service.question_audio("en", payload["attempt_id"], reading["id"])
        with self.assertRaises(ValidationAppError):
            service.question_audio("en", payload["attempt_id"], "nao-existe")

    def test_audio_endpoint(self):
        client = self._client()
        start = client.post("/api/placement/start", json={"lang": "en"}).json()
        listening = next(q for q in start["questions"] if q["kind"] == "listening")
        reading = next(q for q in start["questions"] if q["kind"] == "reading")

        with patch(
            "app.modules.placement.service._default_tts", return_value="AAAA"
        ):
            ok = client.post("/api/placement/audio", json={
                "lang": "en",
                "attempt_id": start["attempt_id"],
                "question_id": listening["id"],
            })
            self.assertEqual(ok.status_code, 200)
            self.assertEqual(ok.json()["audio_base64"], "AAAA")

            bad = client.post("/api/placement/audio", json={
                "lang": "en",
                "attempt_id": start["attempt_id"],
                "question_id": reading["id"],
            })
            self.assertEqual(bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()
