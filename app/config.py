"""Configuração central da aplicação (único lugar com paths/modelos)."""

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    project_root: Path = PROJECT_ROOT
    db_path: Path = PROJECT_ROOT / "study_logs.db"
    ollama_model: str = "meu-tutor"
    ollama_host: str | None = None
    ollama_timeout_s: float = 300.0
    tutor_user_profile: str = "student"
    tutor_user_profile_es: str = "estudiante"
    whisper_model: str = "small"
    voices_dir: Path = PROJECT_ROOT / "voices"
    dictionary_db: Path = PROJECT_ROOT / "data" / "dictionary.db"
    static_dir: Path = PROJECT_ROOT / "static"
    lessons_seed_path: Path = PROJECT_ROOT / "app" / "lessons_seed.json"
    curriculum_seed_path: Path = PROJECT_ROOT / "app" / "curriculum_seed.json"
    videos_seed_path: Path = PROJECT_ROOT / "app" / "videos_seed.json"

    @classmethod
    def from_env(cls) -> "Settings":
        root = PROJECT_ROOT
        return cls(
            project_root=root,
            db_path=Path(os.environ.get("STUDY_DB_PATH", str(root / "study_logs.db"))),
            ollama_model=os.environ.get("OLLAMA_MODEL", "meu-tutor"),
            ollama_host=os.environ.get("OLLAMA_HOST") or None,
            ollama_timeout_s=float(os.environ.get("OLLAMA_TIMEOUT_S", "300")),
            tutor_user_profile=os.environ.get("TUTOR_USER_PROFILE", "student"),
            tutor_user_profile_es=os.environ.get("TUTOR_USER_PROFILE_ES", "estudiante"),
            whisper_model=os.environ.get("WHISPER_MODEL", "small"),
            voices_dir=Path(os.environ.get("VOICES_DIR", str(root / "voices"))),
            dictionary_db=Path(os.environ.get("DICTIONARY_DB", str(root / "data" / "dictionary.db"))),
            static_dir=root / "static",
        )


def get_settings() -> Settings:
    return Settings.from_env()
