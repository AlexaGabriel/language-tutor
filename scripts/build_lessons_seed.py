"""Gera app/lessons_seed.json (80 boards prontos, sem IA).

Este builder é determinístico: monta teoria a partir do título/objetivo/
contexto de cada módulo do currículo e reutiliza os bancos de exemplos por
nível, gerando as 7 atividades no formato validado pelo motor. Serve como
seed v1 imediato. Para conteúdo revisado gerado por IA, use
scripts/pregenerate_lessons.py (uma vez, offline) sobre este mesmo arquivo.

Por padrão preserva aulas autorais (authored-v1) e pré-geradas (ai-pregenerated-v1)
já presentes no arquivo de saída; use --force-static para sobrescrever tudo.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import tutor_engine as engine  # noqa: E402

EXTRA_EXAMPLES = {
    "en": {
        "A1": [
            {"target_sentence": "I like coffee.", "portuguese_translation": "Eu gosto de café.", "usage_note": "Gosto com verbo simples."},
            {"target_sentence": "He has a book.", "portuguese_translation": "Ele tem um livro.", "usage_note": "Terceira pessoa com has."},
            {"target_sentence": "We eat lunch together.", "portuguese_translation": "Nós almoçamos juntos.", "usage_note": "Ação habitual."},
        ],
        "A2": [
            {"target_sentence": "She bought a new phone yesterday.", "portuguese_translation": "Ela comprou um celular novo ontem.", "usage_note": "Passado simples com ontem."},
            {"target_sentence": "Can you help me, please?", "portuguese_translation": "Você pode me ajudar, por favor?", "usage_note": "Pedido educado."},
            {"target_sentence": "I usually take the bus to work.", "portuguese_translation": "Eu costumo pegar o ônibus para o trabalho.", "usage_note": "Hábito com usually."},
        ],
        "B1": [
            {"target_sentence": "Have you ever traveled abroad?", "portuguese_translation": "Você já viajou para o exterior?", "usage_note": "Experiência de vida."},
            {"target_sentence": "Although it was raining, we went out.", "portuguese_translation": "Embora estivesse chovendo, saímos.", "usage_note": "Contraste com although."},
            {"target_sentence": "I need to finish this project today.", "portuguese_translation": "Preciso terminar este projeto hoje.", "usage_note": "Necessidade presente."},
        ],
        "B2": [
            {"target_sentence": "The report was written by the team.", "portuguese_translation": "O relatório foi escrito pela equipe.", "usage_note": "Voz passiva."},
            {"target_sentence": "If I were you, I would accept the offer.", "portuguese_translation": "Se eu fosse você, aceitaria a proposta.", "usage_note": "Conselho hipotético."},
            {"target_sentence": "She has been leading the project since January.", "portuguese_translation": "Ela lidera o projeto desde janeiro.", "usage_note": "Duração até o presente."},
        ],
        "C1": [
            {"target_sentence": "Had I known, I would have acted differently.", "portuguese_translation": "Se eu soubesse, teria agido diferente.", "usage_note": "Condicional invertido."},
            {"target_sentence": "The committee, which met twice, reached a consensus.", "portuguese_translation": "O comitê, que se reuniu duas vezes, chegou a um consenso.", "usage_note": "Oração explicativa."},
            {"target_sentence": "Rarely has such a clear explanation been given.", "portuguese_translation": "Raramente uma explicação tão clara foi dada.", "usage_note": "Inversão com rarely."},
        ],
    },
    "es": {
        "A1": [
            {"target_sentence": "Me gusta el café.", "portuguese_translation": "Eu gosto de café.", "usage_note": "Gosto com verbo simples."},
            {"target_sentence": "Él tiene un libro.", "portuguese_translation": "Ele tem um livro.", "usage_note": "Terceira pessoa com tiene."},
            {"target_sentence": "Almorzamos juntos.", "portuguese_translation": "Nós almoçamos juntos.", "usage_note": "Ação habitual."},
        ],
        "A2": [
            {"target_sentence": "Ayer compró un teléfono nuevo.", "portuguese_translation": "Ela comprou um celular novo ontem.", "usage_note": "Passado simples com ontem."},
            {"target_sentence": "¿Puedes ayudarme, por favor?", "portuguese_translation": "Você pode me ajudar, por favor?", "usage_note": "Pedido educado."},
            {"target_sentence": "Suelo tomar el autobús al trabajo.", "portuguese_translation": "Eu costumo pegar o ônibus para o trabalho.", "usage_note": "Hábito com suelo."},
        ],
        "B1": [
            {"target_sentence": "¿Has viajado alguna vez al extranjero?", "portuguese_translation": "Você já viajou para o exterior?", "usage_note": "Experiência de vida."},
            {"target_sentence": "Aunque llovía, salimos.", "portuguese_translation": "Embora estivesse chovendo, saímos.", "usage_note": "Contraste com aunque."},
            {"target_sentence": "Necesito terminar este proyecto hoy.", "portuguese_translation": "Preciso terminar este projeto hoje.", "usage_note": "Necessidade presente."},
        ],
        "B2": [
            {"target_sentence": "El informe fue escrito por el equipo.", "portuguese_translation": "O relatório foi escrito pela equipe.", "usage_note": "Voz passiva com ser."},
            {"target_sentence": "Si yo fuera tú, aceptaría la oferta.", "portuguese_translation": "Se eu fosse você, aceitaria a proposta.", "usage_note": "Conselho hipotético."},
            {"target_sentence": "Ella lidera el proyecto desde enero.", "portuguese_translation": "Ela lidera o projeto desde janeiro.", "usage_note": "Duração até o presente."},
        ],
        "C1": [
            {"target_sentence": "Si lo hubiera sabido, habría actuado diferente.", "portuguese_translation": "Se eu soubesse, teria agido diferente.", "usage_note": "Condicional passado."},
            {"target_sentence": "El comité, que se reunió dos veces, llegó a un consenso.", "portuguese_translation": "O comitê, que se reuniu duas vezes, chegou a um consenso.", "usage_note": "Oração explicativa."},
            {"target_sentence": "Rara vez se ha dado una explicación tan clara.", "portuguese_translation": "Raramente uma explicação tão clara foi dada.", "usage_note": "Ênfase com rara vez."},
        ],
    },
}

TYPE_GUIDANCE_PT = {
    "grammar": (
        "Observe nos exemplos o padrão da forma: sujeito, verbo e complemento. "
        "Depois produza frases curtas trocando apenas um elemento por vez "
        "(pessoa, lugar ou objeto) antes de variar a estrutura inteira."
    ),
    "vocabulary_chunks": (
        "Trate cada expressão como um bloco pronto, não palavra por palavra. "
        "Repita em voz alta e crie uma frase sua usando o bloco no lugar do exemplo."
    ),
    "dialogue": (
        "Leia os exemplos como turnos de uma conversa: um pedido, uma resposta "
        "e uma continuação natural. Treine os dois papéis e depois varie um deles."
    ),
    "checkpoint_mission": (
        "Esta é uma missão de integração: use juntos o vocabulário e as estruturas "
        "dos módulos anteriores numa situação completa, como numa cena real."
    ),
    "remedial": (
        "Reforce exatamente o ponto fraco indicado no objetivo: compare o erro "
        "provável com a forma correta nos exemplos antes de praticar."
    ),
}

TYPE_PITFALL_PT = {
    "grammar": "Traduzir a estrutura do português palavra por palavra em vez de usar o padrão do idioma alvo.",
    "vocabulary_chunks": "Montar a expressão palavra por palavra em vez de usar o bloco pronto como aparece no idioma.",
    "dialogue": "Responder de forma gramatical, mas pouco natural para um turno de conversa (longa demais ou formal demais).",
    "checkpoint_mission": "Parar na primeira construção conhecida e não tentar combinar o vocabulário novo da unidade.",
    "remedial": "Repetir a construção errada frequente sem comparar com a forma corrigida mostrada no exemplo.",
}

CONSOLIDATION = {
    "en": "Write two sentences of your own using today's pattern.",
    "es": "Escribe dos frases propias con el patrón de hoy.",
}


def example_bank(lang: str, level: str) -> list[dict]:
    bank = engine._fallback_examples_for(lang, level)
    bank.extend(dict(item) for item in EXTRA_EXAMPLES.get(lang, {}).get(level, []))
    unique = []
    seen = set()
    for item in bank:
        key = engine.normalize_answer(item["target_sentence"])
        if key and key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def build_board(module: dict) -> dict:
    lang = module["language"]
    level = module["level"]
    bank = example_bank(lang, level)
    offset = int(module.get("order_index") or 1) % len(bank)
    examples = [dict(bank[(offset + i) % len(bank)]) for i in range(3)]
    guidance = TYPE_GUIDANCE_PT.get(module.get("module_type", "grammar"), TYPE_GUIDANCE_PT["grammar"])
    pitfall = TYPE_PITFALL_PT.get(module.get("module_type", "grammar"), TYPE_PITFALL_PT["grammar"])
    explanation = (
        f"Objetivo desta aula: {module.get('objective', '').strip()}\n"
        f"Contexto de uso: {module.get('context', '').strip()}\n"
        f"{guidance}"
    )
    theory = {
        "title": module["title"],
        "explanation_pt": explanation,
        "examples": examples,
        "common_pitfall_pt": pitfall,
    }
    pseudo_module = {**module, "id": int(module.get("order_index") or 1)}
    activities = engine._postprocess_activities(
        engine._fallback_activities(theory, pseudo_module), pseudo_module["id"]
    )
    board = {
        "title": module["title"],
        "explanation_pt": explanation,
        "examples": examples,
        "common_pitfall_pt": pitfall,
        "activities": activities,
        "consolidation_prompt": CONSOLIDATION.get(lang, CONSOLIDATION["en"]),
        "source": "static-v1",
    }
    errors = engine.validate_board(board, lang)
    if errors:
        raise ValueError(f"Board inválido para {lang}#{module.get('order_index')}: {errors}")
    return board


def build_seed(curriculum_path: Path) -> dict:
    modules = json.loads(curriculum_path.read_text(encoding="utf-8"))
    seed: dict = {"en": {}, "es": {}}
    for module in modules:
        seed[module["language"]][str(module["order_index"])] = build_board(module)
    return seed


PROTECTED_SOURCES = {"authored-v1", "ai-pregenerated-v1"}


def load_protected(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    protected: dict = {}
    for lang, entries in data.items():
        if not isinstance(entries, dict):
            continue
        kept = {
            str(idx): board
            for idx, board in entries.items()
            if isinstance(board, dict) and board.get("source") in PROTECTED_SOURCES
        }
        if kept:
            protected[lang] = kept
    return protected


def main() -> int:
    parser = argparse.ArgumentParser(description="Gera o seed determinístico de aulas prontas.")
    parser.add_argument("--curriculum", default=str(ROOT / "app" / "curriculum_seed.json"))
    parser.add_argument("--out", default=str(ROOT / "app" / "lessons_seed.json"))
    parser.add_argument(
        "--force-static",
        action="store_true",
        help="Sobrescreve também aulas autorais e pré-geradas por IA.",
    )
    args = parser.parse_args()
    out = Path(args.out)
    seed = build_seed(Path(args.curriculum))
    preserved = 0
    if not args.force_static:
        for lang, entries in load_protected(out).items():
            for idx, board in entries.items():
                seed.setdefault(lang, {})[idx] = board
                preserved += 1
    out.write_text(json.dumps(seed, ensure_ascii=False, indent=1), encoding="utf-8")
    total = sum(len(v) for v in seed.values())
    print(f"OK: {total} aulas escritas em {out} ({preserved} preservadas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
