#!/usr/bin/env python3
"""Gera app/lessons_content/es/NN.json (ES) com helpers compactos."""
import json
from pathlib import Path

OUT = Path("app/lessons_content/es")
OUT.mkdir(parents=True, exist_ok=True)

CONS_ES = "Escribe dos frases propias con el patrón de hoy."

def EX(t, pt, note):
    return {"target_sentence": t, "portuguese_translation": pt, "usage_note": note}

def MC(phase, instruction, prompt, options, answer, hint="", explanation=""):
    return {"kind": "multiple_choice", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": options, "answer": answer, "acceptable_answers": [], "hint_pt": hint, "explanation_pt": explanation}

def FB(phase, instruction, prompt, answer, hint="", explanation="", acc=None):
    return {"kind": "fill_blank", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": [], "answer": answer, "acceptable_answers": acc or [answer], "hint_pt": hint, "explanation_pt": explanation}

def RE(phase, instruction, prompt, options, answer, hint="", explanation=""):
    return {"kind": "reorder", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": options, "answer": answer, "acceptable_answers": [], "hint_pt": hint, "explanation_pt": explanation}

def TR(phase, instruction, prompt, answer, hint="", explanation="", acc=None):
    return {"kind": "translate", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": [], "answer": answer, "acceptable_answers": acc or [answer], "hint_pt": hint, "explanation_pt": explanation}

def LI(phase, instruction, prompt, audio, answer, hint="", explanation="", acc=None):
    return {"kind": "listen", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": [], "answer": answer, "acceptable_answers": acc or [answer], "hint_pt": hint, "explanation_pt": explanation, "audio_text": audio}

def L(idx, title, explanation, pitfall, examples, activities, consolidation):
    return {"title": title, "explanation_pt": explanation, "examples": examples, "common_pitfall_pt": pitfall, "activities": activities, "consolidation_prompt": consolidation, "source": "authored-v1"}

def save(idx, board):
    (OUT / f"{idx:02d}.json").write_text(json.dumps(board, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {idx:02d}: {board['title']}")

def act7(kind_seq):
    """kind_seq: list of 7 (kind, phase, instruction, prompt, answer, [options_or_tokens], hint)"""
    out = []
    for (kind, phase, instruction, prompt, answer, rest, hint) in kind_seq:
        if kind == "multiple_choice":
            out.append(MC(phase, instruction, prompt, rest, answer, hint))
        elif kind == "fill_blank":
            out.append(FB(phase, instruction, prompt, answer, hint))
        elif kind == "reorder":
            out.append(RE(phase, instruction, prompt, rest, answer, hint))
        elif kind == "translate":
            out.append(TR(phase, instruction, prompt, answer, hint))
        elif kind == "listen":
            out.append(LI(phase, instruction, prompt, answer, answer, hint))
    return out

PLAN = ["multiple_choice","fill_blank","multiple_choice","reorder","translate","listen","fill_blank"]
PHASES = ["practice","practice","practice","application","application","application","review"]

# ---------------- 1 ----------------
save(1, L(1, "Verbo Ser/Estar y Pronombres Personales",
    "Objetivo: dominar ser/estar, pronombres personales y frases básicas.\nRegra: en español no se separa el verbo; usamos soy, eres, es, somos, sois, son. Para negar, no + verbo.\nErro comum de brasileiro: confundir ser y estar o repetir el verbo.",
    "Confundir ser y estar o repetir el verbo dos veces.",
    [EX("Yo soy estudiante.","Eu sou estudante.","Afirmativa con yo soy."), EX("Ella no está cansada.","Ela não está cansada.","Negativa con no + está."), EX("¿Están ellos listos?","Eles estão prontos?","Pregunta con inversión.")],
    act7([
        ("multiple_choice","practice","Escolha a opção correta.","___ de Brasil.","Soy",["Soy","Es","Eres","Somos"],"Com 'yo' use 'soy'."),
        ("fill_blank","practice","Complete a frase.","Ella ___ profesora.","es","", "Tercera persona usa 'es'."),
        ("multiple_choice","practice","Escolha a negativa.","Ellos son felices. (negativa)","Ellos no son felices.",["Ellos no son felices.","Ellos son no felices.","Ellos son felices no."],"Niegue con 'no'."),
        ("reorder","application","Ordene as palavras.","Forme la pregunta.","¿Están ellos listos?",["¿Están","ellos","listos","?"],"Invierta verbo y sujeto."),
        ("translate","application","Traduza para o inglês.","Nós somos amigos.","Nosotros somos amigos.","", "Use 'nosotros' + 'somos'."),
        ("listen","application","Ouça e escreva a frase.","Listen and type.","Él es mi amigo.",["Él es mi amigo."],"Comece com 'Él es'."),
        ("fill_blank","review","Complete a pergunta.","___ ella tu hermana?","Es",["Es","es"],"Pergunta con 'ella' usa 'Es'."),
    ], CONS_ES))

# ---------------- 2 ----------------
save(2, L(2, "Primeras Conversaciones y Fórmulas de Cortesía",
    "Objetivo: usar saludos, presentaciones y fórmulas de cortesía.\nRegra: bloques listos: 'Hola', '¿Cómo estás?', 'Mucho gusto', 'Por favor', 'Gracias', 'Disculpe'.\nErro comum: traducir literalmente y responder con estado físico real.",
    "Responder '¿Cómo estás?' con detalles personales en vez de fórmulas cortas y educadas.",
    [EX("Mucho gusto.","Prazer em conhecê-lo.","Después de una presentación."), EX("¿Podrías ayudarme, por favor?","Você poderia me ajudar, por favor?","Pedido educado."), EX("Bien, gracias. ¿Y tú?","Estou bem, obrigado. E você?","Respuesta a '¿Cómo estás?'.")],
    act7([
        ("multiple_choice","practice","Escolha a saudação apropriada.","Conoces a un amigo. Di:","¡Hola!",["¡Hola!","Adiós.","Lo siento.","Por favor."],"Saudação informal."),
        ("fill_blank","practice","Complete o diálogo.","A: ¿Cómo estás? B: Bien, ___.","gracias","", "Resposta padrão."),
        ("multiple_choice","practice","Escolha a fórmula de cortesia.","Necesitas pasar entre una multitud. Di:","Disculpe.",["Disculpe.","Lo siento.","Gracias.","Por favor."],"Para passar, use 'disculpe'."),
        ("reorder","application","Ordene as palavras.","Forme a apresentación.","Mucho gusto",["Mucho","gusto"],"Bloco pronto."),
        ("translate","application","Traduza para o inglês.","Muito obrigado.","Gracias por todo.","", "Use 'gracias'."),
        ("listen","application","Ouça e escreva a frase.","Listen and type.","¿Podrías ayudarme, por favor?",["¿Podrías ayudarme, por favor?"],"Comece con '¿Podrías'."),
        ("fill_blank","review","Complete a despedida.","Hasta ___.","luego",["luego","Luego"],"Despedida comum."),
    ], CONS_ES))

# ---------------- 3 ----------------
save(3, L(3, "Presente Simple y Rutinas Diarias",
    "Objetivo: descrever rotinas com presente simples, advérbios de frequência e perguntas.\nRegra: presente simples para hábitos. Tercera persona añade -s. Negativa: do/does + not.\nErro comum: esquecer a 's' na terceira pessoa.",
    "Esquecer a 's' na terceira pessoa.",
    [EX("Ella se despierta a las 7 a.m.","Ela acorda às 7 da manhã.","Tercera persona con -s."), EX("Yo nunca tomo café en la noche.","Eu nunca tomo café à noite.","Adverbio 'nunca' antes del verbo."), EX("¿Trabajan ellos los fines de semana?","Eles trabalham nos fins de semana?","Pregunta con 'Do'.")],
    act7([
        ("multiple_choice","practice","Escolha a forma correta.","Él ___ al trabajo todos los días.","va",["va","vas","vamos","van"],"Tercera persona con -s'."),
        ("fill_blank","practice","Complete a negativa.","Yo ___ no como comida picante.","no","", "Negativa con 'no'."),
        ("multiple_choice","practice","Escolha o advérbio correto.","Ella ___ llega tarde.","nunca",["siempre","nunca","a veces","a menudo"],"Negação de hábito."),
        ("reorder","application","Ordene as palavras.","Forme a pregunta.","¿Juega ella tenis?",["¿Juega","ella","tenis","?"],"Pergunta con '¿Juega?'"),
        ("translate","application","Traduza para o inglês.","Nós sempre jantamos cedo.","Nosotros siempre cenamos temprano.","", "Use 'siempre'."),
        ("listen","application","Ouça e escreva a frase.","Listen and type.","Él no trabaja los domingos.",["Él no trabaja los domingos."],"Comece con 'Él no'."),
        ("fill_blank","review","Complete a pergunta.","___ viven ellos en Londres?","¿Viven",["¿Viven","Viven"],"Pergunta con 'ellos' usa '¿Viven?'."),
    ], CONS_ES))

# ---------------- 4 ----------------
save(4, L(4, "Misión: Café y Viaje",
    "Objetivo: simular un pedido en café y una situación de viaje.\nRegra: integre saudações, pedidos, preguntas e despedidas. Use 'Quisiera', '¿Podrías?', '¿Cuánto cuesta?', '¿Dónde está?'.\nErro comum: responder apenas com palavras isoladas.",
    "Responder com palavras isoladas em vez de frases completas.",
    [EX("Quisiera un café, por favor.","Eu gostaria de um café, por favor.","Pedido educado."), EX("¿Cuánto cuesta el boleto?","Quanto custa a passagem?","Pergunta de preço."), EX("¿Dónde está la parada de autobús?","Onde fica a parada de ônibus?","Pedir dirección.")],
    act7([
        ("multiple_choice","practice","Escolha a frase de pedido.","En un café, quieres pedir. Di:","Quisiera un café, por favor.",["Quisiera un café, por favor.","Café para mí.","Dame café.","Quiero café ya."],"Pedido educado."),
        ("fill_blank","practice","Complete a pergunta de preço.","¿Cuánto ___ el boleto?","cuesta","", "Preço com 'cuesta'."),
        ("multiple_choice","practice","Escolha a pergunta de direção.","Necesitas la parada de autobús. Pregunta:","¿Dónde está la parada de autobús?",["¿Dónde está la parada de autobús?","Parada de autobús ¿dónde?","¿Está parada de autobús?"],"Pergunta con '¿Dónde está?'."),
        ("reorder","application","Ordene as palavras.","Forme o pedido.","Quisiera un té por favor",["Quisiera","un","té","por favor"],"Pedido educado."),
        ("translate","application","Traduza para o inglês.","Onde fica a estação?","¿Dónde está la estación?", "", "Use '¿Dónde está?'."),
        ("listen","application","Ouça e escreva a frase.","Listen and type.","¿Podrías ayudarme, por favor?",["¿Podrías ayudarme, por favor?"],"Comece con '¿Podrías'."),
        ("fill_blank","review","Complete a despedida.","Gracias, ten un lindo ___.","día",["día","Día"],"Despedida comum."),
    ], CONS_ES))

print("done ES 1-4")
