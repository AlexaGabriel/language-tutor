import sqlite3
from datetime import datetime
import ollama
from pydantic import BaseModel, Field

# 1. Contrato exato da resposta da IA (Agnóstico de idioma)
class TutorResponse(BaseModel):
    spoken_reply: str = Field(
        description="A resposta natural do tutor NO IDIOMA ALVO para continuar a conversa. Curta (1 a 3 frases) e terminando com uma pergunta."
    )
    has_error: bool = Field(
        description="True se o aluno cometeu algum erro gramatical, de vocabulário, portunhol ou estrutura não natural. False se a frase estiver boa."
    )
    corrected_sentence: str = Field(
        description="A frase do aluno reescrita de forma natural NO IDIOMA ALVO (vazio se has_error for False)."
    )
    explanation_pt: str = Field(
        description="Explicação curta e direta em PORTUGUÊS sobre o erro cometido (vazio se has_error for False)."
    )
    grammar_topic: str = Field(
        description="Categoria curta do erro (ex: 'Present Perfect', 'Pretérito Indefinido', 'Falso Cognato', 'Prepositions') ou 'None'."
    )

# 2. Configurações específicas por idioma
LANGUAGES = {
    "en": {
        "name": "Inglês",
        "initial_msg": "Hey! Ready to practice English? Tell me: what project or match have you been working on or watching this week?",
        "system_prompt": """
You are an expert English tutor helping a Brazilian software developer (currently A2/B1 level) reach B2 fluency.
Student interests: football tactics, game development, woodworking, and programming.

Rules:
1. Respond in 'spoken_reply' ONLY in English (clear B1 level, natural expressions, max 3 sentences) and ALWAYS end with a follow-up question.
2. Keep the conversation engaging using the student's interests unless they change the topic.
3. Be strict with grammar (Past Simple vs Present Perfect, prepositions, false friends from Portuguese).
4. If there is a mistake, set 'has_error' to true, write the natural English version in 'corrected_sentence', and write a 1-sentence explanation in Portuguese in 'explanation_pt'.
"""
    },
    "es": {
        "name": "Espanhol",
        "initial_msg": "¡Hola! ¿Listo para practicar español? Cuéntame: ¿en qué proyecto has estado trabajando o qué partido viste esta semana?",
        "system_prompt": """
Eres un tutor experto de español ayudando a un desarrollador de software brasileño (nivel inicial/intermedio) a alcanzar fluidez B2.
Intereses del alumno: tácticas de fútbol, desarrollo de videojuegos, carpintería y programación.

Reglas:
1. Responde en 'spoken_reply' ÚNICAMENTE en español (natural, nivel B1, máximo 3 frases) y SIEMPRE termina con una pregunta para mantener la conversación.
2. Usa los intereses del alumno para guiar la charla, a menos que él cambie de tema.
3. Sé estricto con el 'portuñol', falsos cognados (ej: todavía, exquisito, embarazada, rato), tiempos verbales (pretérito perfecto vs indefinido) y pronombres (lo/la/le).
4. Si hay algún error, marca 'has_error' como true, escribe la versión natural en español en 'corrected_sentence', y da una explicación corta de 1 frase en PORTUGUÉS en 'explanation_pt'.
"""
    }
}

# 3. Banco de dados preparado para múltiplos idiomas
def init_db():
    conn = sqlite3.connect("study_logs.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mistakes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            language TEXT,
            user_input TEXT,
            corrected TEXT,
            topic TEXT,
            explanation TEXT
        )
    """)
    conn.commit()
    return conn

def log_mistake(conn, lang: str, user_input: str, resp: TutorResponse):
    if resp.has_error:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO mistakes (timestamp, language, user_input, corrected, topic, explanation) VALUES (?, ?, ?, ?, ?, ?)",
            (datetime.now().isoformat(), lang, user_input, resp.corrected_sentence, resp.grammar_topic, resp.explanation_pt)
        )
        conn.commit()

def start_session(lang_code: str):
    config = LANGUAGES[lang_code]
    messages = [{"role": "system", "content": config["system_prompt"]}]
    initial_msg = config["initial_msg"]
    messages.append({"role": "assistant", "content": initial_msg})
    print(f"\n--- Modo {config['name']} ativado (comandos: /en, /es, sair) ---")
    print(f"Tutor: {initial_msg}\n")
    return messages

def run_tutor():
    conn = init_db()
    print("=== Multi-Language AI Tutor v1 ===")
    
    choice = ""
    while choice not in LANGUAGES:
        choice = input("Escolha o idioma inicial (en = Inglês | es = Espanhol): ").strip().lower()

    current_lang = choice
    messages = start_session(current_lang)

    while True:
        user_input = input("Você: ").strip()
        
        if user_input.lower() in ["sair", "exit", "quit"]:
            break
        if not user_input:
            continue

        # Troca dinâmica de idioma no meio da sessão
        if user_input.lower() in ["/en", "/es"]:
            current_lang = user_input.lower().replace("/", "")
            messages = start_session(current_lang)
            continue

        messages.append({"role": "user", "content": user_input})

        response = ollama.chat(
            model="qwen3.5:4b",
            messages=messages,
            format=TutorResponse.model_json_schema(),
            think=False,
            options={"temperature": 0.4}
        )

        tutor_data = TutorResponse.model_validate_json(response.message.content)
        log_mistake(conn, current_lang, user_input, tutor_data)

        print()
        if tutor_data.has_error:
            print(f"  [Correção ({tutor_data.grammar_topic})]: {tutor_data.corrected_sentence}")
            print(f"  [Dica]: {tutor_data.explanation_pt}\n")
        
        print(f"Tutor: {tutor_data.spoken_reply}\n")
        messages.append({"role": "assistant", "content": tutor_data.spoken_reply})

    conn.close()
    print("Sessão encerrada. Seus logs foram salvos em study_logs.db.")

if __name__ == "__main__":
    run_tutor()