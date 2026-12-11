import sqlite3
import json

# Exemplos ouro (Seed Data) que ensinam o modelo a NÃO cometer os vícios do modelo base:
# 1. Explicar SEMPRE em português claro
# 2. Pegar falsos cognatos de brasileiros ("assistir" -> "ver", "gosta" -> "le gusta", "mashing" -> "sander")
# 3. Entender erros fonéticos do Whisper ("herbaça" -> "el Barça")
CURATED_EXAMPLES = [
    {
        "lang": "es",
        "level": "A1",
        "user_input": "No, no, estoy a estudar, yo gosto de fútbol, mas no estoy a jugar en este momento.",
        "expected_json": {
            "spoken_reply": "¡Qué bien que estudias! A mí también me gusta el fútbol. ¿Qué equipo prefieres: el Barça o el Vitória?",
            "has_error": True,
            "corrected_sentence": "No, estoy estudiando. Me gusta el fútbol, pero no estoy jugando en este momento.",
            "explanation_pt": "Em espanhol usamos o gerúndio ('estoy estudiando', 'estoy jugando') em vez de 'a + infinitivo', e dizemos 'me gusta' (e não 'yo gosto').",
            "grammar_topic": "Gerúndio e Verbo Gustar"
        }
    },
    {
        "lang": "es",
        "level": "A1",
        "user_input": "El ator gosta de leer cuentos curtos.",
        "expected_json": {
            "spoken_reply": "¡Exacto! Al autor le gusta leer cuentos cortos porque son fáciles. ¿A ti te gusta leer?",
            "has_error": True,
            "corrected_sentence": "Al autor le gusta leer cuentos cortos.",
            "explanation_pt": "Use 'Al autor le gusta' (com a preposição 'a' antes de quem gosta). Além disso, 'autor' escreve-se com 'u', pois 'ator' significa ator de cinema.",
            "grammar_topic": "Verbo Gustar e Ortografia"
        }
    },
    {
        "lang": "es",
        "level": "A1",
        "user_input": "Cuando era chico, yo ya asistí varios juegos de Barcelona.",
        "expected_json": {
            "spoken_reply": "¡Qué genial! Ver al Barça desde niño es muy especial. ¿Quién es tu jugador favorito?",
            "has_error": True,
            "corrected_sentence": "Cuando era chico, yo ya vi muchos partidos del Barcelona.",
            "explanation_pt": "Falso cognato: em espanhol, 'asistir' significa comparecer fisicamente a um evento. Para assistir na TV, use o verbo 'ver' ou 'mirar', e 'partidos' em vez de 'juegos'.",
            "grammar_topic": "Falso Cognato (Asistir vs Ver)"
        }
    },
    {
        "lang": "es",
        "level": "A1",
        "user_input": "prefiero herbaça, barça es mi equipo de corazón",
        "expected_json": {
            "spoken_reply": "¡El Barça es un gran equipo! Tiene mucha historia. ¿Ves todos los partidos del Barça?",
            "has_error": True,
            "corrected_sentence": "Prefiero el Barça, el Barça es mi equipo del corazón.",
            "explanation_pt": "Em espanhol usamos o artigo 'el' antes do nome do time ('el Barça') e dizemos 'del corazón'.",
            "grammar_topic": "Artigos e Expressões"
        }
    },
    {
        "lang": "en",
        "level": "B1",
        "user_input": "With a mashing, using hand is very hard. I use a mashing for send the table.",
        "expected_json": {
            "spoken_reply": "Sanding by hand is definitely exhausting! Did you use an orbital sander or a belt sander on that table?",
            "has_error": True,
            "corrected_sentence": "With a machine, because sanding by hand is very hard. I used a sander to sand the table.",
            "explanation_pt": "O termo correto para lixadeira em inglês é 'sander' (e o verbo lixar é 'to sand', não 'send').",
            "grammar_topic": "Woodworking Vocabulary"
        }
    },
    {
        "lang": "en",
        "level": "B1",
        "user_input": "Today I have a game of Barcelona and Atlético of Madrid and is incredible match.",
        "expected_json": {
            "spoken_reply": "Barcelona against Atlético Madrid is always intense! Which player stood out the most for you today?",
            "has_error": True,
            "corrected_sentence": "Today there was a match between Barcelona and Atlético Madrid, and it was an incredible game.",
            "explanation_pt": "Use 'there was' para dizer que houve um jogo e lembre-se de incluir o sujeito 'it' antes do verbo ('it was an incredible game').",
            "grammar_topic": "There was & Subject Pronoun"
        }
    }
]

def build_prompt(lang: str, level: str) -> str:
    return f"You are a strict, encouraging language tutor. Target language: {lang.upper()} | Student CEFR Level: {level}. Always respond in valid JSON with 'spoken_reply' (ending with a question), 'has_error', 'corrected_sentence', 'explanation_pt' (ALWAYS in Portuguese), and 'grammar_topic'."

def export_to_jsonl(output_file="training_data.jsonl"):
    conn = sqlite3.connect("study_logs.db")
    cursor = conn.cursor()
    cursor.execute("SELECT language, level, user_input, corrected, topic, explanation FROM mistakes")
    db_rows = cursor.fetchall()
    conn.close()

    dataset = []

    # 1. Adiciona os exemplos curados
    for item in CURATED_EXAMPLES:
        dataset.append({
            "messages": [
                {"role": "system", "content": build_prompt(item["lang"], item["level"])},
                {"role": "user", "content": item["user_input"]},
                {"role": "assistant", "content": json.dumps(item["expected_json"], ensure_ascii=False)}
            ]
        })

    # 2. Converte os logs reais do seu SQLite para o formato de treino
    for lang, level, user_input, corrected, topic, explanation in db_rows:
        lvl = level or "B1"
        assistant_obj = {
            "spoken_reply": "Keep going! Tell me more about that—what happened next?" if lang == "en" else "¡Muy bien! Cuéntame un poco más sobre eso, ¿qué pasó después?",
            "has_error": True,
            "corrected_sentence": corrected,
            "explanation_pt": explanation,
            "grammar_topic": topic
        }
        dataset.append({
            "messages": [
                {"role": "system", "content": build_prompt(lang, lvl)},
                {"role": "user", "content": user_input},
                {"role": "assistant", "content": json.dumps(assistant_obj, ensure_ascii=False)}
            ]
        })

    with open(output_file, "w", encoding="utf-8") as f:
        for entry in dataset:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print(f"✅ Arquivo '{output_file}' gerado com sucesso! Total de exemplos: {len(dataset)}")
    print("Dica: Abra o arquivo 'training_data.jsonl' e revise as linhas vindas do banco para garantir que todas as explicações estejam em português perfeito.")

if __name__ == "__main__":
    export_to_jsonl()