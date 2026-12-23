import json
import re
import sqlite3
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path

DB_PATH = str(Path(__file__).resolve().parent.parent / "study_logs.db")
BASE_DIR = Path(__file__).resolve().parent
CURRICULUM_SEED_PATH = BASE_DIR / "curriculum_seed.json"
LESSONS_SEED_PATH = BASE_DIR / "lessons_seed.json"
LESSONS_CACHE: dict | None = None

LEVEL_ORDER = ["A1", "A2", "B1", "B2", "C1"]
RECENT_MISTAKE_DAYS = 30
RECENT_REMEDIAL_DAYS = 14

TOPIC_ALIASES = [
    ("present perfect vs. prepositions", "present perfect vs past simple"),
    ("present perfect vs past simple", "present perfect vs past simple"),
    ("has been versus past simple", "present perfect vs past simple"),
    ("present perfect", "present perfect vs past simple"),
    ("past simple", "past simple"),
    ("falso cognato", "false friends"),
    ("falsos cognados", "false friends"),
    ("false friend", "false friends"),
    ("presente simple", "present simple"),
    ("present simple", "present simple"),
    ("sujeto y verbo", "subject-verb agreement"),
    ("subject-verb", "subject-verb agreement"),
    ("vocabulario y ortografia", "basic vocabulary and spelling"),
    ("preposition", "prepositions"),
]

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "have", "has", "was",
    "were", "you", "your", "are", "but", "not", "about", "they", "them", "their",
    "que", "para", "com", "uma", "um", "dos", "das", "por", "como", "mais", "mas",
    "seu", "sua", "ele", "ela", "isso", "este", "esta", "muito", "tambem", "também",
    "el", "la", "los", "las", "con", "por", "para", "una", "uno", "del", "que",
    "pero", "como", "mas", "sus", "este", "esta", "muy", "también",
}


from app.platform.db.connection import connect as _connect


def get_connection():
    return _connect(DB_PATH)


def _now() -> str:
    return datetime.now().isoformat()


def _cutoff(days: int) -> str:
    return (datetime.now() - timedelta(days=days)).isoformat()


def _row_to_module(row) -> dict | None:
    if row is None:
        return None
    item = dict(row)
    try:
        item["mastered_concepts"] = json.loads(item.get("mastered_concepts") or "[]")
    except (TypeError, ValueError):
        item["mastered_concepts"] = []
    try:
        item["activity_results"] = json.loads(item.get("activity_results") or "[]")
    except (TypeError, ValueError):
        item["activity_results"] = []
    item.setdefault("activity_index", 0)
    return item


def _row_to_memory(row) -> dict:
    item = dict(row)
    try:
        item["keywords"] = json.loads(item.get("keywords") or "[]")
    except (TypeError, ValueError):
        item["keywords"] = []
    return item


def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mistakes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            language TEXT,
            level TEXT,
            user_input TEXT,
            corrected TEXT,
            topic TEXT,
            explanation TEXT,
            reviewed_count INTEGER DEFAULT 0
        )
    """)
    mistake_columns = {
        row[1] for row in cursor.execute("PRAGMA table_info(mistakes)").fetchall()
    }
    if "attempts" not in mistake_columns:
        cursor.execute(
            "ALTER TABLE mistakes ADD COLUMN attempts INTEGER DEFAULT 1"
        )
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS translation_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            language TEXT NOT NULL,
            source_norm TEXT NOT NULL,
            context_hash TEXT NOT NULL DEFAULT '',
            translation TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'llm',
            created_at TEXT,
            updated_at TEXT,
            UNIQUE(language, source_norm, context_hash)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lesson_judgements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            module_key TEXT NOT NULL,
            activity_index INTEGER NOT NULL,
            answer_norm TEXT NOT NULL,
            equivalent INTEGER NOT NULL DEFAULT 0,
            corrected TEXT DEFAULT '',
            explanation_pt TEXT DEFAULT '',
            created_at TEXT,
            UNIQUE(module_key, activity_index, answer_norm)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            language TEXT,
            scenario TEXT,
            role TEXT,
            content TEXT,
            correction_json TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS session_context (
            language TEXT PRIMARY KEY,
            scenario TEXT DEFAULT 'daily',
            summary TEXT DEFAULT ''
        )
    """)
    cursor.execute("INSERT OR IGNORE INTO session_context (language, scenario, summary) VALUES ('en', 'daily', '')")
    cursor.execute("INSERT OR IGNORE INTO session_context (language, scenario, summary) VALUES ('es', 'daily', '')")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS flashcards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            language TEXT,
            level TEXT,
            term TEXT,
            translation TEXT,
            context_title TEXT,
            mastered_count INTEGER DEFAULT 0
        )
    """)
    flashcard_columns = {
        row[1] for row in cursor.execute("PRAGMA table_info(flashcards)").fetchall()
    }
    for column, ddl in (
        ("next_review_at", "ALTER TABLE flashcards ADD COLUMN next_review_at TEXT"),
        ("interval_days", "ALTER TABLE flashcards ADD COLUMN interval_days REAL DEFAULT 0"),
        ("ease", "ALTER TABLE flashcards ADD COLUMN ease REAL DEFAULT 2.5"),
        ("reps", "ALTER TABLE flashcards ADD COLUMN reps INTEGER DEFAULT 0"),
        ("lapses", "ALTER TABLE flashcards ADD COLUMN lapses INTEGER DEFAULT 0"),
    ):
        if column not in flashcard_columns:
            cursor.execute(ddl)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            language TEXT PRIMARY KEY,
            level TEXT
        )
    """)
    cursor.execute("INSERT OR IGNORE INTO settings (language, level) VALUES ('en', 'B1')")
    cursor.execute("INSERT OR IGNORE INTO settings (language, level) VALUES ('es', 'A1')")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS curriculum_modules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            language TEXT NOT NULL,
            level TEXT NOT NULL,
            order_index INTEGER NOT NULL,
            module_type TEXT NOT NULL,
            title TEXT NOT NULL,
            objective TEXT DEFAULT '',
            status TEXT DEFAULT 'locked',
            score INTEGER DEFAULT 0,
            mastered_concepts TEXT DEFAULT '[]',
            xp_awarded INTEGER DEFAULT 0,
            completed_at TEXT,
            created_at TEXT,
            topic_key TEXT DEFAULT '',
            unit TEXT DEFAULT '',
            theme TEXT DEFAULT '',
            context TEXT DEFAULT ''
        )
    """)
    module_columns = {
        row[1] for row in cursor.execute("PRAGMA table_info(curriculum_modules)").fetchall()
    }
    if "xp_awarded" not in module_columns:
        cursor.execute(
            "ALTER TABLE curriculum_modules ADD COLUMN xp_awarded INTEGER DEFAULT 0"
        )
    if "activity_index" not in module_columns:
        cursor.execute(
            "ALTER TABLE curriculum_modules ADD COLUMN activity_index INTEGER DEFAULT 0"
        )
    if "activity_results" not in module_columns:
        cursor.execute(
            "ALTER TABLE curriculum_modules ADD COLUMN activity_results TEXT DEFAULT '[]'"
        )
    for column in ("unit", "theme", "context"):
        if column not in module_columns:
            cursor.execute(
                f"ALTER TABLE curriculum_modules ADD COLUMN {column} TEXT DEFAULT ''"
            )
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lesson_boards (
            module_id INTEGER PRIMARY KEY,
            board_json TEXT NOT NULL,
            version INTEGER DEFAULT 2,
            created_at TEXT,
            FOREIGN KEY (module_id) REFERENCES curriculum_modules(id) ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lesson_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            module_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            lesson_data_json TEXT,
            timestamp TEXT,
            FOREIGN KEY (module_id) REFERENCES curriculum_modules(id) ON DELETE CASCADE
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS student_memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            language TEXT NOT NULL,
            category TEXT NOT NULL,
            content TEXT NOT NULL,
            keywords TEXT DEFAULT '[]',
            importance INTEGER DEFAULT 1,
            source TEXT DEFAULT 'chat',
            created_at TEXT,
            last_seen_at TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS student_progress (
            language TEXT PRIMARY KEY,
            xp INTEGER DEFAULT 0,
            updated_at TEXT
        )
    """)
    cursor.execute("INSERT OR IGNORE INTO student_progress (language, xp, updated_at) VALUES ('en', 0, ?)", (_now(),))
    cursor.execute("INSERT OR IGNORE INTO student_progress (language, xp, updated_at) VALUES ('es', 0, ?)", (_now(),))

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS study_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            language TEXT NOT NULL,
            kind TEXT NOT NULL,
            xp_delta INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_study_events_lang_created ON study_events(language, created_at)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_curriculum_lang_order ON curriculum_modules(language, order_index)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_lesson_messages_module ON lesson_messages(module_id, id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_mistakes_lang_topic ON mistakes(language, topic)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_memories_lang_category ON student_memories(language, category)")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS placement_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            language TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT,
            estimated_level TEXT DEFAULT '',
            confidence TEXT DEFAULT '',
            scores_json TEXT DEFAULT '{}',
            answers_json TEXT DEFAULT '{}',
            writing_prompt_id TEXT DEFAULT '',
            writing_text TEXT DEFAULT '',
            writing_level TEXT DEFAULT ''
        )
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_placement_lang_created ON placement_attempts(language, created_at)")

    _seed_curriculum(conn)
    _seed_lesson_boards(conn)
    conn.commit()
    conn.close()

    for lang in ("en", "es"):
        ensure_curriculum_for_level(lang, get_level(lang))


def _seed_curriculum(conn):
    if not CURRICULUM_SEED_PATH.exists():
        raise FileNotFoundError(f"Curriculum seed not found: {CURRICULUM_SEED_PATH}")

    with CURRICULUM_SEED_PATH.open("r", encoding="utf-8") as handle:
        seed_modules = json.load(handle)

    for lang in ("en", "es"):
        existing_rows = conn.execute(
            """SELECT id, level, title, status, score, xp_awarded, activity_index
               FROM curriculum_modules WHERE language = ?""",
            (lang,),
        ).fetchall()
        grouped = {}
        for row in existing_rows:
            key = (normalize_topic(row["title"]), row["level"])
            grouped.setdefault(key, []).append(row)

        existing = {}
        for key, rows in grouped.items():
            rows.sort(
                key=lambda row: (
                    row["status"] in ("completed", "in_progress"),
                    row["score"] or 0,
                    row["xp_awarded"] or 0,
                    row["activity_index"] or 0,
                    -row["id"],
                ),
                reverse=True,
            )
            keep = rows[0]
            existing[key] = keep["id"]
            for duplicate in rows[1:]:
                has_progress = (
                    duplicate["status"] in ("completed", "in_progress")
                    or (duplicate["score"] or 0) > 0
                    or (duplicate["xp_awarded"] or 0) > 0
                    or (duplicate["activity_index"] or 0) > 0
                )
                if not has_progress:
                    conn.execute(
                        "DELETE FROM curriculum_modules WHERE id = ?", (duplicate["id"],)
                    )
        for module in seed_modules:
            if module.get("language") != lang:
                continue
            title = module["title"]
            key = (normalize_topic(title), module["level"])
            metadata = (
                module["level"],
                int(module["order_index"]),
                module["module_type"],
                title,
                module.get("objective", ""),
                normalize_topic(title),
                module.get("unit", ""),
                module.get("theme", ""),
                module.get("context", ""),
            )
            module_id = existing.get(key)
            if module_id is not None:
                conn.execute(
                    """UPDATE curriculum_modules
                       SET level = ?, order_index = ?, module_type = ?, title = ?,
                           objective = ?, topic_key = ?, unit = ?, theme = ?, context = ?
                       WHERE id = ?""",
                    (*metadata, module_id),
                )
                continue
            conn.execute(
                """INSERT INTO curriculum_modules
                   (language, unit, theme, context, level, order_index, module_type, title,
                    objective, status, score, mastered_concepts, completed_at, created_at, topic_key)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'locked', 0, '[]', NULL, ?, ?)""",
                (
                    module["language"],
                    module.get("unit", ""),
                    module.get("theme", ""),
                    module.get("context", ""),
                    module["level"],
                    int(module["order_index"]),
                    module["module_type"],
                    title,
                    module.get("objective", ""),
                    _now(),
                    normalize_topic(title),
                ),
            )

        conn.execute(
            """UPDATE curriculum_modules
               SET order_index = 1000 + id,
                   unit = CASE WHEN unit IS NULL OR unit = '' THEN 'Reforço personalizado' ELSE unit END,
                   theme = CASE WHEN theme IS NULL OR theme = '' THEN 'review' ELSE theme END,
                   context = CASE WHEN context IS NULL OR context = ''
                                  THEN 'Aula criada a partir dos erros recorrentes do aluno.'
                                  ELSE context END
               WHERE language = ? AND module_type = 'remedial'""",
            (lang,),
        )


def ensure_curriculum_for_level(lang_code: str, level: str):
    if level not in LEVEL_ORDER:
        level = "A1"
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM curriculum_modules WHERE language = ? ORDER BY order_index",
            (lang_code,),
        ).fetchall()
        if not rows:
            return

        current_idx = LEVEL_ORDER.index(level)

        for row in rows:
            row_idx = LEVEL_ORDER.index(row["level"])
            if row_idx < current_idx and row["status"] == "locked":
                conn.execute(
                    "UPDATE curriculum_modules SET status = 'available' WHERE id = ?",
                    (row["id"],),
                )

        level_rows = [row for row in rows if row["level"] == level]
        has_active = any(row["status"] in ("in_progress", "available") for row in level_rows)
        if not has_active:
            next_row = next((row for row in level_rows if row["status"] != "completed"), None)
            if next_row is not None:
                conn.execute(
                    "UPDATE curriculum_modules SET status = 'available' WHERE id = ?",
                    (next_row["id"],),
                )
            else:
                next_level_rows = [
                    row for row in rows if LEVEL_ORDER.index(row["level"]) > current_idx
                ]
                if next_level_rows:
                    first_next = min(next_level_rows, key=lambda row: row["order_index"])
                    if first_next["status"] == "locked":
                        conn.execute(
                            "UPDATE curriculum_modules SET status = 'available' WHERE id = ?",
                            (first_next["id"],),
                        )

        conn.commit()
    finally:
        conn.close()


def get_level(lang_code: str) -> str:
    conn = get_connection()
    row = conn.execute("SELECT level FROM settings WHERE language = ?", (lang_code,)).fetchone()
    conn.close()
    return row["level"] if row else "A1"


def set_level(lang_code: str, new_level: str):
    conn = get_connection()
    conn.execute("UPDATE settings SET level = ? WHERE language = ?", (new_level, lang_code))
    conn.commit()
    conn.close()
    ensure_curriculum_for_level(lang_code, new_level)


def get_module(module_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute("SELECT * FROM curriculum_modules WHERE id = ?", (module_id,)).fetchone()
    conn.close()
    return _row_to_module(row)


def get_curriculum(lang_code: str) -> dict:
    level = get_level(lang_code)
    ensure_curriculum_for_level(lang_code, level)
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM curriculum_modules WHERE language = ? ORDER BY order_index",
        (lang_code,),
    ).fetchall()
    conn.close()
    modules = [_row_to_module(row) for row in rows]
    current = get_current_module(lang_code)
    progress = get_student_progress(lang_code)
    return {
        "language": lang_code,
        "level": level,
        "modules": modules,
        "current_module": current,
        "xp": progress["xp"],
    }


def get_current_module(lang_code: str) -> dict | None:
    level = get_level(lang_code)
    conn = get_connection()
    row = conn.execute(
        """SELECT * FROM curriculum_modules
           WHERE language = ? AND status = 'in_progress'
           ORDER BY order_index LIMIT 1""",
        (lang_code,),
    ).fetchone()
    if row is None:
        row = conn.execute(
            """SELECT * FROM curriculum_modules
               WHERE language = ? AND status = 'available' AND level = ?
               ORDER BY order_index LIMIT 1""",
            (lang_code, level),
        ).fetchone()
    if row is None:
        row = conn.execute(
            """SELECT * FROM curriculum_modules
               WHERE language = ? AND status = 'available'
               ORDER BY order_index LIMIT 1""",
            (lang_code,),
        ).fetchone()
    conn.close()
    return _row_to_module(row)


def set_module_in_progress(module_id: int) -> dict:
    module = get_module(module_id)
    if module is None:
        raise ValueError("Módulo não encontrado.")
    if module["status"] == "locked":
        raise ValueError("Este módulo ainda está bloqueado.")
    if module["status"] not in ("in_progress", "completed"):
        conn = get_connection()
        conn.execute(
            "UPDATE curriculum_modules SET status = 'in_progress' WHERE id = ?",
            (module_id,),
        )
        conn.commit()
        conn.close()
    return get_module(module_id)


def update_module_progress(
    module_id: int,
    score: int | None = None,
    mastered_concepts: list[str] | None = None,
    status: str | None = None,
    xp_awarded: int | None = None,
    activity_index: int | None = None,
    activity_results: list[dict] | None = None,
) -> dict | None:
    parts = []
    params = []
    if score is not None:
        parts.append("score = ?")
        params.append(max(0, min(100, int(score))))
    if mastered_concepts is not None:
        parts.append("mastered_concepts = ?")
        params.append(json.dumps(mastered_concepts, ensure_ascii=False))
    if activity_index is not None:
        parts.append("activity_index = ?")
        params.append(max(0, int(activity_index)))
    if activity_results is not None:
        parts.append("activity_results = ?")
        params.append(json.dumps(activity_results, ensure_ascii=False))
    if xp_awarded is not None:
        parts.append("xp_awarded = ?")
        params.append(max(0, min(100, int(xp_awarded))))
    if status is not None:
        parts.append("status = ?")
        params.append(status)
        if status == "completed":
            parts.append("completed_at = ?")
            params.append(_now())
    if not parts:
        return get_module(module_id)

    params.append(module_id)
    conn = get_connection()
    conn.execute(
        f"UPDATE curriculum_modules SET {', '.join(parts)} WHERE id = ?",
        params,
    )
    conn.commit()
    conn.close()
    return get_module(module_id)


def persist_lesson_progress(
    module_id: int,
    board: dict,
    results: list[dict],
    activity_index: int,
) -> dict:
    """Atualiza aula, XP e evento de estudo na mesma transação serializada."""
    from app.modules.lessons.domain import (
        compute_score,
        is_lesson_complete,
        mastered_from_results,
        xp_award,
    )

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM curriculum_modules WHERE id = ?", (module_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Módulo não encontrado.")
        module = _row_to_module(row)
        language = module["language"]
        total = len(board.get("activities") or [])
        score = compute_score(results, total)
        completed = is_lesson_complete(results, total)
        status = "completed" if completed else "in_progress"
        xp_total_module, xp_earned = xp_award(
            score, completed, module.get("xp_awarded")
        )
        next_index = (
            total if completed
            else max(0, min(int(activity_index), max(total - 1, 0)))
        )
        stamp = _now()

        sets = [
            "score = ?",
            "mastered_concepts = ?",
            "status = ?",
            "xp_awarded = ?",
            "activity_index = ?",
            "activity_results = ?",
        ]
        params = [
            score,
            json.dumps(mastered_from_results(results), ensure_ascii=False),
            status,
            xp_total_module,
            next_index,
            json.dumps(results, ensure_ascii=False),
        ]
        if completed:
            sets.append("completed_at = ?")
            params.append(stamp)
        params.append(module_id)
        conn.execute(
            f"UPDATE curriculum_modules SET {', '.join(sets)} WHERE id = ?",
            params,
        )

        next_module = None
        if completed:
            next_row = conn.execute(
                """SELECT * FROM curriculum_modules
                   WHERE language = ? AND order_index > ?
                   ORDER BY order_index LIMIT 1""",
                (language, module["order_index"]),
            ).fetchone()
            if next_row is not None:
                if next_row["status"] == "locked":
                    conn.execute(
                        "UPDATE curriculum_modules SET status = 'available' WHERE id = ?",
                        (next_row["id"],),
                    )
                    next_row = conn.execute(
                        "SELECT * FROM curriculum_modules WHERE id = ?",
                        (next_row["id"],),
                    ).fetchone()
                next_module = _row_to_module(next_row)

        conn.execute(
            "INSERT OR IGNORE INTO student_progress (language, xp, updated_at) VALUES (?, 0, ?)",
            (language, stamp),
        )
        if xp_earned:
            conn.execute(
                "UPDATE student_progress SET xp = xp + ?, updated_at = ? WHERE language = ?",
                (xp_earned, stamp, language),
            )
        xp_row = conn.execute(
            "SELECT xp FROM student_progress WHERE language = ?", (language,)
        ).fetchone()
        xp_total = xp_row["xp"] if xp_row else 0

        was_completed = module.get("status") == "completed"
        if completed and not was_completed:
            conn.execute(
                "INSERT INTO study_events (language, kind, xp_delta, created_at) VALUES (?, ?, ?, ?)",
                (language, "lesson_completed", xp_earned, stamp),
            )
        elif xp_earned > 0:
            conn.execute(
                "INSERT INTO study_events (language, kind, xp_delta, created_at) VALUES (?, ?, ?, ?)",
                (language, "lesson_progress", xp_earned, stamp),
            )

        conn.commit()
        updated = _row_to_module(
            conn.execute(
                "SELECT * FROM curriculum_modules WHERE id = ?", (module_id,)
            ).fetchone()
        )
        return {
            "module": updated,
            "completed": completed,
            "xp_earned": xp_earned,
            "xp_total": xp_total,
            "next_module": next_module,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def unlock_next_module(module_id: int) -> dict | None:
    current = get_module(module_id)
    if current is None:
        return None
    conn = get_connection()
    row = conn.execute(
        """SELECT * FROM curriculum_modules
           WHERE language = ? AND order_index > ?
           ORDER BY order_index LIMIT 1""",
        (current["language"], current["order_index"]),
    ).fetchone()
    if row is not None and row["status"] == "locked":
        conn.execute(
            "UPDATE curriculum_modules SET status = 'available' WHERE id = ?",
            (row["id"],),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM curriculum_modules WHERE id = ?", (row["id"],)
        ).fetchone()
    conn.close()
    return _row_to_module(row)


def save_lesson_message(module_id: int, role: str, content: str, lesson_data: dict | None = None):
    conn = get_connection()
    conn.execute(
        """INSERT INTO lesson_messages
           (module_id, role, content, lesson_data_json, timestamp)
           VALUES (?, ?, ?, ?, ?)""",
        (
            module_id,
            role,
            content,
            json.dumps(lesson_data, ensure_ascii=False) if lesson_data else None,
            _now(),
        ),
    )
    conn.commit()
    conn.close()


def get_lesson_messages(module_id: int) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM lesson_messages WHERE module_id = ? ORDER BY id",
        (module_id,),
    ).fetchall()
    conn.close()
    messages = []
    for row in rows:
        item = dict(row)
        try:
            item["lesson_data"] = (
                json.loads(item["lesson_data_json"]) if item["lesson_data_json"] else None
            )
        except (TypeError, ValueError):
            item["lesson_data"] = None
        messages.append(item)
    return messages


def delete_lesson_messages(module_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM lesson_messages WHERE module_id = ?", (module_id,))
    conn.commit()
    conn.close()


def reset_lesson(module_id: int) -> dict:
    module = get_module(module_id)
    if module is None:
        raise ValueError("Módulo não encontrado.")
    if module["status"] == "locked":
        raise ValueError("Este módulo ainda está bloqueado.")
    conn = get_connection()
    conn.execute("DELETE FROM lesson_messages WHERE module_id = ?", (module_id,))
    conn.execute(
        """UPDATE curriculum_modules
           SET status = 'in_progress', score = 0, mastered_concepts = '[]',
               activity_index = 0, activity_results = '[]', completed_at = NULL
           WHERE id = ?""",
        (module_id,),
    )
    conn.commit()
    conn.close()
    return get_module(module_id)


def save_lesson_board(module_id: int, board: dict):
    conn = get_connection()
    conn.execute(
        """INSERT INTO lesson_boards (module_id, board_json, version, created_at)
           VALUES (?, ?, 2, ?)
           ON CONFLICT(module_id) DO UPDATE SET
               board_json = excluded.board_json,
               version = excluded.version,
               created_at = excluded.created_at""",
        (module_id, json.dumps(board, ensure_ascii=False), _now()),
    )
    conn.commit()
    conn.close()


def get_lesson_board(module_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT board_json FROM lesson_boards WHERE module_id = ?", (module_id,)
    ).fetchone()
    conn.close()
    if row is None:
        return None
    try:
        board = json.loads(row["board_json"])
    except (TypeError, ValueError):
        return None
    return board if isinstance(board, dict) else None


def load_lessons_seed() -> dict:
    global LESSONS_CACHE
    if LESSONS_CACHE is not None:
        return LESSONS_CACHE
    if not LESSONS_SEED_PATH.exists():
        LESSONS_CACHE = {}
        return LESSONS_CACHE
    try:
        with LESSONS_SEED_PATH.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        LESSONS_CACHE = {}
        return LESSONS_CACHE
    LESSONS_CACHE = data if isinstance(data, dict) else {}
    return LESSONS_CACHE


def get_static_lesson_board(module: dict) -> dict | None:
    seed = load_lessons_seed().get(module.get("language", ""), {})
    if not isinstance(seed, dict):
        return None
    board = seed.get(str(module.get("order_index")))
    return dict(board) if isinstance(board, dict) else None


def _seed_lesson_boards(conn) -> None:
    seed = load_lessons_seed()
    if not seed:
        return
    rows = conn.execute(
        """SELECT cm.id, cm.language, cm.order_index
           FROM curriculum_modules cm
           LEFT JOIN lesson_boards lb ON lb.module_id = cm.id
           WHERE lb.module_id IS NULL"""
    ).fetchall()
    for row in rows:
        board = seed.get(row["language"], {}).get(str(row["order_index"]))
        if not isinstance(board, dict):
            continue
        conn.execute(
            """INSERT INTO lesson_boards (module_id, board_json, version, created_at)
               VALUES (?, ?, 3, ?)
               ON CONFLICT(module_id) DO NOTHING""",
            (row["id"], json.dumps(board, ensure_ascii=False), _now()),
        )


def delete_lesson_board(module_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM lesson_boards WHERE module_id = ?", (module_id,))
    conn.commit()
    conn.close()


def get_lesson_snapshot(module_id: int) -> dict | None:
    module = get_module(module_id)
    if module is None:
        return None
    board = get_lesson_board(module_id)
    activities = board.get("activities", []) if isinstance(board, dict) else []
    results = module.get("activity_results") or []
    return {
        "module": module,
        "board": board,
        "progress": {
            "activity_index": module.get("activity_index", 0),
            "activity_results": results,
            "total": len(activities),
            "correct": sum(1 for item in results if item.get("status") == "correct"),
            "score": module["score"],
        },
    }


def get_student_progress(lang_code: str) -> dict:
    conn = get_connection()
    conn.execute(
        "INSERT OR IGNORE INTO student_progress (language, xp, updated_at) VALUES (?, 0, ?)",
        (lang_code, _now()),
    )
    row = conn.execute(
        "SELECT xp, updated_at FROM student_progress WHERE language = ?",
        (lang_code,),
    ).fetchone()
    conn.commit()
    conn.close()
    return {"xp": row["xp"] if row else 0, "updated_at": row["updated_at"] if row else None}


def add_xp(lang_code: str, amount: int) -> int:
    conn = get_connection()
    conn.execute(
        "INSERT OR IGNORE INTO student_progress (language, xp, updated_at) VALUES (?, 0, ?)",
        (lang_code, _now()),
    )
    conn.execute(
        "UPDATE student_progress SET xp = xp + ?, updated_at = ? WHERE language = ?",
        (int(amount), _now(), lang_code),
    )
    conn.commit()
    row = conn.execute(
        "SELECT xp FROM student_progress WHERE language = ?", (lang_code,)
    ).fetchone()
    conn.close()
    return row["xp"] if row else 0


def log_mistake(lang: str, level: str, user_input: str, has_error: bool, corrected: str, topic: str, explanation: str):
    if not has_error:
        return
    conn = get_connection()
    existing = conn.execute(
        """SELECT id FROM mistakes
           WHERE language = ? AND user_input = ? AND corrected = ? AND topic = ?
           ORDER BY id DESC LIMIT 1""",
        (lang, user_input, corrected, topic),
    ).fetchone()
    if existing is not None:
        conn.execute(
            "UPDATE mistakes SET attempts = COALESCE(attempts, 1) + 1, timestamp = ? WHERE id = ?",
            (_now(), existing["id"]),
        )
    else:
        conn.execute(
            """INSERT INTO mistakes
               (timestamp, language, level, user_input, corrected, topic, explanation, reviewed_count, attempts)
               VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1)""",
            (_now(), lang, level, user_input, corrected, topic, explanation),
        )
    conn.commit()
    conn.close()


def get_top_weaknesses(lang_code: str, limit: int = 3) -> list[str]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT topic FROM mistakes WHERE language = ? AND topic != 'None' GROUP BY topic ORDER BY COUNT(*) DESC LIMIT ?",
        (lang_code, limit)
    ).fetchall()
    conn.close()
    return [r["topic"] for r in rows]


def get_review_items(lang_code: str, limit: int = 5) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, user_input, corrected, topic, explanation, reviewed_count, COALESCE(attempts, 1) AS attempts FROM mistakes WHERE language = ? ORDER BY reviewed_count ASC, id DESC LIMIT ?",
        (lang_code, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def increment_review(mistake_id: int) -> bool:
    conn = get_connection()
    cursor = conn.execute(
        "UPDATE mistakes SET reviewed_count = reviewed_count + 1 WHERE id = ?",
        (mistake_id,),
    )
    conn.commit()
    conn.close()
    return cursor.rowcount > 0


def get_stats() -> dict:
    conn = get_connection()
    stats = {}
    for code in ["en", "es"]:
        lvl = get_level(code)
        totals = conn.execute(
            "SELECT COUNT(*) as total, COALESCE(SUM(reviewed_count), 0) as reviewed FROM mistakes WHERE language = ?",
            (code,)
        ).fetchone()
        topics = conn.execute(
            "SELECT topic, COUNT(*) as count FROM mistakes WHERE language = ? AND topic != 'None' GROUP BY topic ORDER BY count DESC LIMIT 4",
            (code,)
        ).fetchall()
        modules_total = conn.execute(
            "SELECT COUNT(*) FROM curriculum_modules WHERE language = ?", (code,)
        ).fetchone()[0]
        modules_completed = conn.execute(
            "SELECT COUNT(*) FROM curriculum_modules WHERE language = ? AND status = 'completed'",
            (code,),
        ).fetchone()[0]
        xp_row = conn.execute(
            "SELECT xp FROM student_progress WHERE language = ?", (code,)
        ).fetchone()
        current_row = conn.execute(
            """SELECT id, title, level, status, order_index FROM curriculum_modules
               WHERE language = ? AND status = 'in_progress'
               ORDER BY order_index LIMIT 1""",
            (code,),
        ).fetchone()
        if current_row is None:
            current_row = conn.execute(
                """SELECT id, title, level, status, order_index FROM curriculum_modules
                   WHERE language = ? AND status = 'available' AND level = ?
                   ORDER BY order_index LIMIT 1""",
                (code, lvl),
            ).fetchone()
        stats[code] = {
            "level": lvl,
            "total_mistakes": totals["total"],
            "total_reviewed": totals["reviewed"],
            "top_topics": [dict(t) for t in topics],
            "xp": xp_row["xp"] if xp_row else 0,
            "modules_total": modules_total,
            "modules_completed": modules_completed,
            "current_module": dict(current_row) if current_row else None,
        }
    conn.close()
    return stats


def save_flashcard(lang: str, level: str, term: str, translation: str, context_title: str = ""):
    conn = get_connection()
    existing = conn.execute(
        "SELECT id FROM flashcards WHERE language = ? AND LOWER(term) = LOWER(?)",
        (lang, term.strip())
    ).fetchone()
    created = False
    if not existing:
        conn.execute(
            """INSERT INTO flashcards
               (timestamp, language, level, term, translation, context_title, mastered_count, next_review_at)
               VALUES (?, ?, ?, ?, ?, ?, 0, ?)""",
            (datetime.now().isoformat(), lang, level, term.strip(), translation.strip(),
             context_title.strip(), datetime.now().isoformat())
        )
        conn.commit()
        created = True
    conn.close()
    return created


def get_flashcards(lang_code: str) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        """SELECT id, level, term, translation, context_title, mastered_count,
                  next_review_at, interval_days, ease, reps, lapses
           FROM flashcards WHERE language = ?
           ORDER BY mastered_count ASC, id DESC""",
        (lang_code,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def increment_flashcard(card_id: int) -> bool:
    conn = get_connection()
    cursor = conn.execute("UPDATE flashcards SET mastered_count = mastered_count + 1 WHERE id = ?", (card_id,))
    conn.commit()
    found = cursor.rowcount > 0
    conn.close()
    return found


def grade_flashcard(card_id: int, grade: str) -> bool:
    from app.modules.flashcards.domain import apply_grade

    conn = get_connection()
    row = conn.execute(
        "SELECT interval_days, ease, reps, lapses FROM flashcards WHERE id = ?",
        (card_id,)
    ).fetchone()
    if row is None:
        conn.close()
        return False
    result = apply_grade(row["interval_days"], row["ease"], row["reps"], grade, datetime.now())
    if result.mastered_delta is None:
        mastered_sql = "mastered_count = 0"
    elif result.mastered_delta < 0:
        mastered_sql = "mastered_count = MAX(0, mastered_count - 1)"
    else:
        mastered_sql = "mastered_count = mastered_count + 1"
    conn.execute(
        f"""UPDATE flashcards SET {mastered_sql}, interval_days = ?, ease = ?,
           reps = ?, lapses = lapses + ?, next_review_at = ? WHERE id = ?""",
        (result.interval_days, result.ease, result.reps, result.lapses_increment,
         result.due_at.isoformat(), card_id),
    )
    conn.commit()
    conn.close()
    return True


def update_flashcard(
    card_id: int,
    term: str,
    translation: str,
    context_title: str = "",
    level: str | None = None,
) -> dict | None:
    clean_term = str(term or "").strip()
    clean_translation = str(translation or "").strip()
    clean_context = str(context_title or "").strip()
    if not clean_term or not clean_translation:
        raise ValueError("Termo e tradução são obrigatórios.")
    conn = get_connection()
    row = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
    if row is None:
        conn.close()
        return None
    duplicate = conn.execute(
        """SELECT id FROM flashcards
           WHERE language = ? AND LOWER(term) = LOWER(?) AND id != ?""",
        (row["language"], clean_term, card_id),
    ).fetchone()
    if duplicate is not None:
        conn.close()
        raise ValueError("TERMO_DUPLICADO")
    content_changed = (
        clean_term != (row["term"] or "").strip()
        or clean_translation != (row["translation"] or "").strip()
    )
    new_level = level if level else row["level"]
    if content_changed:
        conn.execute(
            """UPDATE flashcards
               SET term = ?, translation = ?, context_title = ?, level = ?,
                   mastered_count = 0, interval_days = 0, reps = 0, next_review_at = ?
               WHERE id = ?""",
            (clean_term, clean_translation, clean_context, new_level, _now(), card_id),
        )
    else:
        conn.execute(
            """UPDATE flashcards
               SET term = ?, translation = ?, context_title = ?, level = ?
               WHERE id = ?""",
            (clean_term, clean_translation, clean_context, new_level, card_id),
        )
    conn.commit()
    updated = conn.execute("SELECT * FROM flashcards WHERE id = ?", (card_id,)).fetchone()
    conn.close()
    return dict(updated) if updated else None


def get_cached_translation(lang: str, source_norm: str, context_hash: str = "") -> str | None:
    conn = get_connection()
    row = conn.execute(
        """SELECT translation FROM translation_cache
           WHERE language = ? AND source_norm = ? AND context_hash = ?
           LIMIT 1""",
        (lang, source_norm, context_hash),
    ).fetchone()
    if row is None and context_hash:
        row = conn.execute(
            """SELECT translation FROM translation_cache
               WHERE language = ? AND source_norm = ? AND context_hash = ''
               LIMIT 1""",
            (lang, source_norm),
        ).fetchone()
    conn.close()
    return row["translation"] if row else None


def set_cached_translation(
    lang: str, source_norm: str, translation: str, source: str = "llm", context_hash: str = ""
) -> None:
    clean = str(translation or "").strip()
    if not clean or not source_norm:
        return
    conn = get_connection()
    conn.execute(
        """INSERT INTO translation_cache
               (language, source_norm, context_hash, translation, source, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(language, source_norm, context_hash) DO UPDATE SET
               translation = excluded.translation,
               source = excluded.source,
               updated_at = excluded.updated_at""",
        (lang, source_norm, context_hash, clean, source, _now(), _now()),
    )
    conn.commit()
    conn.close()


def get_lesson_judgement(module_key: str, activity_index: int, answer_norm: str) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        """SELECT equivalent, corrected, explanation_pt FROM lesson_judgements
           WHERE module_key = ? AND activity_index = ? AND answer_norm = ?""",
        (module_key, int(activity_index), answer_norm),
    ).fetchone()
    conn.close()
    if row is None:
        return None
    return {
        "equivalent": bool(row["equivalent"]),
        "corrected": row["corrected"] or "",
        "explanation_pt": row["explanation_pt"] or "",
    }


def delete_lesson_judgements(module_key: str) -> None:
    conn = get_connection()
    conn.execute(
        "DELETE FROM lesson_judgements WHERE module_key = ?", (module_key,)
    )
    conn.commit()
    conn.close()


def set_lesson_judgement(
    module_key: str, activity_index: int, answer_norm: str,
    equivalent: bool, corrected: str = "", explanation_pt: str = "",
) -> None:
    conn = get_connection()
    conn.execute(
        """INSERT INTO lesson_judgements
               (module_key, activity_index, answer_norm, equivalent, corrected, explanation_pt, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(module_key, activity_index, answer_norm) DO UPDATE SET
               equivalent = excluded.equivalent,
               corrected = excluded.corrected,
               explanation_pt = excluded.explanation_pt""",
        (module_key, int(activity_index), answer_norm, 1 if equivalent else 0,
         corrected or "", explanation_pt or "", _now()),
    )
    conn.commit()
    conn.close()


def delete_flashcard(card_id: int) -> bool:
    conn = get_connection()
    cursor = conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,))
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


def get_session_context(lang_code: str) -> dict:
    conn = get_connection()
    row = conn.execute("SELECT scenario, summary FROM session_context WHERE language = ?", (lang_code,)).fetchone()
    conn.close()
    return dict(row) if row else {"scenario": "daily", "summary": ""}


def update_session_scenario(lang_code: str, scenario: str):
    conn = get_connection()
    conn.execute("UPDATE session_context SET scenario = ? WHERE language = ?", (scenario, lang_code))
    conn.commit()
    conn.close()


def update_session_summary(lang_code: str, new_summary: str):
    conn = get_connection()
    conn.execute("UPDATE session_context SET summary = ? WHERE language = ?", (new_summary, lang_code))
    conn.commit()
    conn.close()


def save_chat_message(lang_code: str, scenario: str, role: str, content: str, correction: dict | None = None):
    conn = get_connection()
    corr_str = json.dumps(correction, ensure_ascii=False) if correction else None
    conn.execute(
        "INSERT INTO chat_messages (timestamp, language, scenario, role, content, correction_json) VALUES (?, ?, ?, ?, ?, ?)",
        (datetime.now().isoformat(), lang_code, scenario, role, content, corr_str)
    )
    conn.commit()
    conn.close()


def get_chat_history(lang_code: str, limit: int = 20) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        """SELECT id, role, content, correction_json, scenario
           FROM chat_messages
           WHERE language = ?
           ORDER BY id DESC LIMIT ?""",
        (lang_code, limit)
    ).fetchall()
    conn.close()

    history = []
    for r in reversed(rows):
        item = {
            "role": r["role"],
            "content": r["content"],
            "correction": json.loads(r["correction_json"]) if r["correction_json"] else None
        }
        history.append(item)
    return history


def clear_chat_history(lang_code: str):
    conn = get_connection()
    conn.execute("DELETE FROM chat_messages WHERE language = ?", (lang_code,))
    conn.commit()
    conn.close()


def normalize_topic(topic: str) -> str:
    text = re.sub(r"\s+", " ", str(topic or "").strip().lower())
    text = text.strip(" .,;:!?")
    if not text:
        return ""
    for alias, canonical in TOPIC_ALIASES:
        if alias in text:
            return canonical
    return text[:80]


def _topics_match(topic_a: str, topic_b: str) -> bool:
    a = normalize_topic(topic_a)
    b = normalize_topic(topic_b)
    if not a or not b:
        return False
    if a == b or a in b or b in a:
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.75


def count_mistakes_for_topic(lang_code: str, topic: str, days: int = RECENT_MISTAKE_DAYS) -> int:
    conn = get_connection()
    rows = conn.execute(
        "SELECT topic FROM mistakes WHERE language = ? AND timestamp >= ?",
        (lang_code, _cutoff(days)),
    ).fetchall()
    conn.close()
    return sum(1 for row in rows if _topics_match(topic, row["topic"]))


def has_recent_remedial(lang_code: str, topic: str, days: int = RECENT_REMEDIAL_DAYS) -> bool:
    cutoff = _cutoff(days)
    conn = get_connection()
    rows = conn.execute(
        """SELECT * FROM curriculum_modules
           WHERE language = ? AND module_type = 'remedial'""",
        (lang_code,),
    ).fetchall()
    conn.close()
    for row in rows:
        key = row["topic_key"] or row["title"]
        if not _topics_match(topic, key):
            continue
        if row["status"] in ("available", "in_progress"):
            return True
        if (row["created_at"] and row["created_at"] >= cutoff) or (
            row["completed_at"] and row["completed_at"] >= cutoff
        ):
            return True
    return False


def inject_remedial_lesson(lang_code: str, topic: str, level: str | None = None) -> dict | None:
    normalized = normalize_topic(topic)
    if not normalized or normalized in ("none", "geral"):
        return None
    if count_mistakes_for_topic(lang_code, normalized) < 3:
        return None
    if has_recent_remedial(lang_code, normalized):
        return None

    current = get_current_module(lang_code)
    if current is None:
        return None

    conn = get_connection()
    max_remedial_order = conn.execute(
        """SELECT COALESCE(MAX(order_index), 1000)
           FROM curriculum_modules
           WHERE language = ? AND module_type = 'remedial'""",
        (lang_code,),
    ).fetchone()[0]
    insert_order = max(1001, int(max_remedial_order) + 1)
    clean_topic = str(topic or "").strip()
    title = f"Reforço: {clean_topic[:80]}"
    objective = (
        f"Aula de reforço focada em {clean_topic[:120]}, criada a partir dos erros "
        "recorrentes registrados pelo tutor."
    )

    conn.execute(
        """INSERT INTO curriculum_modules
           (language, unit, theme, context, level, order_index, module_type, title, objective,
            status, score, mastered_concepts, completed_at, created_at, topic_key)
           VALUES (?, 'Reforço personalizado', 'review',
                   'Aula criada a partir dos erros recorrentes do aluno.', ?, ?, 'remedial', ?, ?,
                   'available', 0, '[]', NULL, ?, ?)""",
        (
            lang_code,
            level or current["level"],
            insert_order,
            title,
            objective,
            _now(),
            normalized,
        ),
    )
    conn.commit()
    new_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    return get_module(new_id)


def maybe_inject_remedials(lang_code: str) -> list[dict]:
    created = []
    for topic in get_top_weaknesses(lang_code, limit=5):
        module = inject_remedial_lesson(lang_code, topic)
        if module is not None:
            created.append(module)
    return created


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zà-ÿ0-9']+", str(text or "").lower())
    return {word for word in words if len(word) > 2 and word not in STOPWORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def upsert_memory(
    lang_code: str,
    category: str,
    content: str,
    keywords: list[str] | None = None,
    importance: int = 1,
    source: str = "chat",
) -> int | None:
    content = str(content or "").strip()
    if not content:
        return None
    keywords = [str(word).strip() for word in (keywords or []) if str(word).strip()]
    now = _now()

    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM student_memories WHERE language = ?", (lang_code,)
    ).fetchall()
    best_row = None
    best_score = 0.0
    new_tokens = _tokens(content)
    for row in rows:
        score = _jaccard(new_tokens, _tokens(row["content"]))
        if score > best_score:
            best_score = score
            best_row = row

    if best_row is not None and best_score >= 0.7:
        existing_keywords = set(json.loads(best_row["keywords"] or "[]"))
        existing_keywords.update(keywords)
        new_content = content if len(content) > len(best_row["content"]) else best_row["content"]
        conn.execute(
            """UPDATE student_memories
               SET content = ?, keywords = ?, importance = MAX(importance, ?), last_seen_at = ?
               WHERE id = ?""",
            (
                new_content,
                json.dumps(sorted(existing_keywords), ensure_ascii=False),
                int(importance),
                now,
                best_row["id"],
            ),
        )
        memory_id = best_row["id"]
    else:
        conn.execute(
            """INSERT INTO student_memories
               (language, category, content, keywords, importance, source, created_at, last_seen_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                lang_code,
                category or "fact",
                content,
                json.dumps(keywords, ensure_ascii=False),
                int(importance),
                source,
                now,
                now,
            ),
        )
        memory_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

    conn.commit()
    conn.close()
    return memory_id


def get_memories(lang_code: str, limit: int = 100) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        """SELECT * FROM student_memories WHERE language = ?
           ORDER BY importance DESC, last_seen_at DESC LIMIT ?""",
        (lang_code, limit),
    ).fetchall()
    conn.close()
    return [_row_to_memory(row) for row in rows]


def get_relevant_memories(lang_code: str, query: str, limit: int = 6) -> list[dict]:
    memories = get_memories(lang_code, limit=200)
    if not memories:
        return []
    query_tokens = _tokens(query)
    now = datetime.now()
    scored = []
    for memory in memories:
        memory_tokens = _tokens(memory["content"]) | set(memory.get("keywords", []))
        overlap = len(query_tokens & memory_tokens)
        if overlap == 0:
            continue
        score = overlap * 3.0 + float(memory.get("importance", 1)) * 0.5
        last_seen = memory.get("last_seen_at")
        if last_seen:
            try:
                days = (now - datetime.fromisoformat(last_seen)).days
                if days <= 7:
                    score += 2.0
                elif days <= 30:
                    score += 1.0
            except ValueError:
                pass
        scored.append((score, memory))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [memory for score, memory in scored[:limit]]


def delete_memory(lang_code: str, memory_id: int) -> bool:
    conn = get_connection()
    cursor = conn.execute(
        "DELETE FROM student_memories WHERE id = ? AND language = ?",
        (memory_id, lang_code),
    )
    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()
    return deleted


def clear_memories(lang_code: str):
    conn = get_connection()
    conn.execute("DELETE FROM student_memories WHERE language = ?", (lang_code,))
    conn.commit()
    conn.close()


def _row_to_placement_attempt(row) -> dict | None:
    if row is None:
        return None
    item = dict(row)
    for field in ("scores_json", "answers_json"):
        try:
            item[field] = json.loads(item.get(field) or "{}")
        except (TypeError, ValueError):
            item[field] = {}
    return item


def create_placement_attempt(lang_code: str, answers_json: dict) -> int:
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO placement_attempts (language, status, created_at, answers_json) VALUES (?, 'pending', ?, ?)",
        (lang_code, _now(), json.dumps(answers_json, ensure_ascii=False)),
    )
    conn.commit()
    attempt_id = cursor.lastrowid
    conn.close()
    return int(attempt_id)


def get_placement_attempt(attempt_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM placement_attempts WHERE id = ?", (attempt_id,)
    ).fetchone()
    conn.close()
    return _row_to_placement_attempt(row)


def save_placement_result(
    attempt_id: int,
    estimated_level: str,
    confidence: str,
    scores: dict,
    answers: dict,
    writing_text: str = "",
    writing_level: str = "",
) -> None:
    conn = get_connection()
    conn.execute(
        """UPDATE placement_attempts
           SET status = 'done', estimated_level = ?, confidence = ?,
               scores_json = ?, answers_json = ?, writing_text = ?, writing_level = ?
           WHERE id = ?""",
        (
            estimated_level,
            confidence,
            json.dumps(scores, ensure_ascii=False),
            json.dumps(answers, ensure_ascii=False),
            writing_text,
            writing_level,
            attempt_id,
        ),
    )
    conn.commit()
    conn.close()


def list_placement_attempts(lang_code: str, limit: int = 20) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        """SELECT * FROM placement_attempts
           WHERE language = ? AND status = 'done'
           ORDER BY id DESC LIMIT ?""",
        (lang_code, limit),
    ).fetchall()
    conn.close()
    return [_row_to_placement_attempt(row) for row in rows]


# --- Eventos de estudo + dashboard "Hoje" (streak/meta/plano) ---

DAILY_ACTION_GOAL = 5


def record_study_event(lang_code: str, kind: str, xp_delta: int = 0, created_at: str | None = None) -> None:
    """Registra uma ação de estudo (base do streak e da meta do Hoje).

    Best-effort por design: qualquer falha apenas encerra o registro — um erro
    de telemetria nunca pode quebrar o fluxo de estudo que o originou.
    """
    if not lang_code or not kind:
        return
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO study_events (language, kind, xp_delta, created_at) VALUES (?, ?, ?, ?)",
            (lang_code, kind, int(xp_delta or 0), created_at or _now()),
        )
        conn.commit()
    except sqlite3.Error:
        return
    finally:
        conn.close()


def _parse_day(value):
    try:
        return datetime.fromisoformat(str(value)).date()
    except (TypeError, ValueError):
        return None


def _compute_streak(days_desc: list, today) -> int:
    """Dias consecutivos até hoje (ou até ontem, mantendo a sequência viva)."""
    if not days_desc:
        return 0
    first = _parse_day(days_desc[0])
    if first is None:
        return 0
    if first < today - timedelta(days=1):
        return 0
    streak = 0
    expected = first
    for value in days_desc:
        if _parse_day(value) != expected:
            break
        streak += 1
        expected -= timedelta(days=1)
    return streak


def _current_module_for_today(conn, lang_code: str, level: str):
    row = conn.execute(
        """SELECT id, title, level, status, order_index FROM curriculum_modules
           WHERE language = ? AND status = 'in_progress' ORDER BY order_index LIMIT 1""",
        (lang_code,),
    ).fetchone()
    if row is not None:
        return dict(row)
    row = conn.execute(
        """SELECT id, title, level, status, order_index FROM curriculum_modules
           WHERE language = ? AND status = 'available' AND level = ? ORDER BY order_index LIMIT 1""",
        (lang_code, level),
    ).fetchone()
    return dict(row) if row is not None else None


def _build_today_plan(current_module, due_flashcards: int, pending_mistakes: int) -> list[dict]:
    plan: list[dict] = []
    if current_module is not None:
        plan.append({
            "type": "continue_lesson",
            "title": current_module["title"],
            "detail": f"{current_module['level']} · aula atual da trilha",
            "module_id": current_module["id"],
            "cta": "Continuar aula",
        })
    if due_flashcards > 0:
        plan.append({
            "type": "review_flashcards",
            "title": "Flashcards vencidos",
            "detail": f"{due_flashcards} para revisar hoje",
            "cta": "Revisar agora",
        })
    if pending_mistakes > 0:
        plan.append({
            "type": "review_mistakes",
            "title": "Erros recentes",
            "detail": f"{pending_mistakes} sem revisão",
            "cta": "Ver erros",
        })
    plan.append({
        "type": "translation",
        "title": "Tradução guiada",
        "detail": "Traduza um texto curto no seu nível",
        "cta": "Traduzir",
    })
    plan.append({
        "type": "reading",
        "title": "Leitura guiada",
        "detail": "Leia e responda à pergunta de compreensão",
        "cta": "Ler",
    })
    plan.append({
        "type": "writing",
        "title": "Escrita guiada",
        "detail": "Escreva um texto curto e receba correções",
        "cta": "Escrever",
    })
    plan.append({
        "type": "chat",
        "title": "Conversa com o tutor",
        "detail": "Pratique falando ou escrevendo no idioma alvo",
        "cta": "Conversar",
    })
    return plan


def get_today_dashboard(lang_code: str) -> dict:
    today = datetime.now().date()
    today_key = today.isoformat()
    level = get_level(lang_code)
    conn = get_connection()
    try:
        day_rows = conn.execute(
            """SELECT DISTINCT substr(created_at, 1, 10) AS day FROM study_events
               WHERE language = ? ORDER BY day DESC""",
            (lang_code,),
        ).fetchall()
        today_rows = conn.execute(
            """SELECT kind, COUNT(*) AS total, COALESCE(SUM(xp_delta), 0) AS xp
               FROM study_events WHERE language = ? AND substr(created_at, 1, 10) = ?
               GROUP BY kind""",
            (lang_code, today_key),
        ).fetchall()
        due_row = conn.execute(
            """SELECT COUNT(*) AS total FROM flashcards WHERE language = ?
               AND (next_review_at IS NULL OR next_review_at <= ?)""",
            (lang_code, _now()),
        ).fetchone()
        pending_row = conn.execute(
            "SELECT COUNT(*) AS total FROM mistakes WHERE language = ? AND COALESCE(reviewed_count, 0) = 0",
            (lang_code,),
        ).fetchone()
        current_module = _current_module_for_today(conn, lang_code, level)
    finally:
        conn.close()

    by_kind = {row["kind"]: row["total"] for row in today_rows}
    today_events = sum(by_kind.values())
    today_xp = sum(int(row["xp"] or 0) for row in today_rows)
    due_flashcards = int(due_row["total"] or 0)
    pending_mistakes = int(pending_row["total"] or 0)
    return {
        "lang": lang_code,
        "level": level,
        "date": today_key,
        "streak_days": _compute_streak([row["day"] for row in day_rows], today),
        "studied_today": today_events > 0,
        "daily_goal": DAILY_ACTION_GOAL,
        "today": {"events": today_events, "xp": today_xp, "by_kind": by_kind},
        "xp_total": get_student_progress(lang_code)["xp"],
        "due_flashcards": due_flashcards,
        "pending_mistakes": pending_mistakes,
        "current_module": current_module,
        "weaknesses": get_top_weaknesses(lang_code, 3),
        "plan": _build_today_plan(current_module, due_flashcards, pending_mistakes),
    }
