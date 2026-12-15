#!/usr/bin/env python3
"""Gera app/lessons_content/es/NN.json (ES) - aulas 2-10."""
import json
from pathlib import Path

OUT = Path("app/lessons_content/es")
OUT.mkdir(parents=True, exist_ok=True)
CONS_ES = "Escribe dos frases propias con el patrón de hoy."

def W(title, expl, pitfall, examples, acts, cons=CONS_ES):
    return {"title": title, "explanation_pt": expl, "examples": examples,
            "common_pitfall_pt": pitfall, "activities": acts,
            "consolidation_prompt": cons, "source": "authored-v1"}

def save(i, b):
    (OUT / f"{i:02d}.json").write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", i)

def ex(t, pt, n): return {"target_sentence": t, "portuguese_translation": pt, "usage_note": n}

# ---------------- 2 ----------------
save(2, W("Primeras Conversaciones y Fórmulas de Cortesía",
    "Objetivo: usar saludos, presentaciones y fórmulas de cortesía.\nRegra: bloques listos: 'Hola', '¿Cómo estás?', 'Mucho gusto', 'Por favor', 'Gracias', 'Disculpe'.\nErro comum: traducir literalmente y responder con estado físico real.",
    "Responder '¿Cómo estás?' con detalles personales en vez de fórmulas cortas y educadas.",
    [ex("Mucho gusto.","Prazer em conhecê-lo.","Después de una presentación."),
     ex("¿Podrías ayudarme, por favor?","Você poderia me ajudar, por favor?","Pedido educado."),
     ex("Bien, gracias. ¿Y tú?","Estou bem, obrigado. E você?","Respuesta a '¿Cómo estás?'.")],
    [
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha a saudação apropriada.","prompt":"Conoces a un amigo. Di:","options":["¡Hola!","Adiós.","Lo siento.","Por favor."],"answer":"¡Hola!","acceptable_answers":[],"hint_pt":"Saudação informal.","explanation_pt":"¡Hola! = olá."},
     {"kind":"fill_blank","phase":"practice","instruction_pt":"Complete o diálogo.","prompt":"A: ¿Cómo estás? B: Bien, ___.","options":[],"answer":"gracias","acceptable_answers":["gracias"],"hint_pt":"Resposta padrão.","explanation_pt":"Bien, gracias."},
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha a fórmula de cortesia.","prompt":"Necesitas pasar entre una multitud. Di:","options":["Disculpe.","Lo siento.","Gracias.","Por favor."],"answer":"Disculpe.","acceptable_answers":[],"hint_pt":"Para passar, use 'disculpe'.","explanation_pt":"Disculpe = com licença."},
     {"kind":"reorder","phase":"application","instruction_pt":"Ordene as palavras.","prompt":"Forme a apresentación.","options":["Mucho","gusto"],"answer":"Mucho gusto","acceptable_answers":[],"hint_pt":"Bloco pronto.","explanation_pt":"Mucho gusto."},
     {"kind":"translate","phase":"application","instruction_pt":"Traduza para o inglês.","prompt":"Muito obrigado.","options":[],"answer":"Gracias por todo.","acceptable_answers":["Gracias por todo.","Muchas gracias."],"hint_pt":"Use 'gracias'.","explanation_pt":"Gracias = obrigado."},
     {"kind":"listen","phase":"application","instruction_pt":"Ouça e escreva a frase.","prompt":"Listen and type.","options":[],"answer":"¿Podrías ayudarme, por favor?","acceptable_answers":["¿Podrías ayudarme, por favor?"],"hint_pt":"Comece con '¿Podrías'.","explanation_pt":"Pedido educado.","audio_text":"¿Podrías ayudarme, por favor?"},
     {"kind":"fill_blank","phase":"review","instruction_pt":"Complete a despedida.","prompt":"Hasta ___.","options":[],"answer":"luego","acceptable_answers":["luego","Luego"],"hint_pt":"Despedida comum.","explanation_pt":"Hasta luego = até logo."},
    ]))

# ---------------- 3 ----------------
save(3, W("Presente Simple y Rutinas Diarias",
    "Objetivo: descrever rotinas com presente simples, advérbios de frequência e perguntas.\nRegra: presente simples para hábitos. Tercera persona añade -s. Negativa: do/does + not.\nErro comum: esquecer a 's' na terceira pessoa.",
    "Esquecer a 's' na terceira pessoa.",
    [ex("Ella se despierta a las 7 a.m.","Ela acorda às 7 da manhã.","Tercera persona con -s."),
     ex("Yo nunca tomo café en la noche.","Eu nunca tomo café à noite.","Adverbio 'nunca' antes del verbo."),
     ex("¿Trabajan ellos los fines de semana?","Eles trabalham nos fins de semana?","Pregunta con 'Do'.")],
    [
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha a forma correta.","prompt":"Él ___ al trabajo todos los días.","options":["va","vas","vamos","van"],"answer":"va","acceptable_answers":[],"hint_pt":"Tercera persona con -s.","explanation_pt":"Él va = ele vai."},
     {"kind":"fill_blank","phase":"practice","instruction_pt":"Complete a negativa.","prompt":"Yo ___ no como comida picante.","options":[],"answer":"no","acceptable_answers":["no"],"hint_pt":"Negativa con 'no'.","explanation_pt":"Yo no como = eu não como."},
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha o advérbio correto.","prompt":"Ella ___ llega tarde.","options":["siempre","nunca","a veces","a menudo"],"answer":"nunca","acceptable_answers":[],"hint_pt":"Negação de hábito.","explanation_pt":"Nunca = nunca."},
     {"kind":"reorder","phase":"application","instruction_pt":"Ordene as palavras.","prompt":"Forme a pregunta.","options":["¿Juega","ella","tenis","?"],"answer":"¿Juega ella tenis?","acceptable_answers":[],"hint_pt":"Pergunta con '¿Juega?'","explanation_pt":"¿Juega + ella + tenis?"},
     {"kind":"translate","phase":"application","instruction_pt":"Traduza para o inglês.","prompt":"Nós sempre jantamos cedo.","options":[],"answer":"Nosotros siempre cenamos temprano.","acceptable_answers":["Nosotros siempre cenamos temprano."],"hint_pt":"Use 'siempre'.","explanation_pt":"Nosotros siempre + verbo."},
     {"kind":"listen","phase":"application","instruction_pt":"Ouça e escreva a frase.","prompt":"Listen and type.","options":[],"answer":"Él no trabaja los domingos.","acceptable_answers":["Él no trabaja los domingos."],"hint_pt":"Comece con 'Él no'.","explanation_pt":"Negativa con 'no trabaja'.","audio_text":"Él no trabaja los domingos."},
     {"kind":"fill_blank","phase":"review","instruction_pt":"Complete a pergunta.","prompt":"___ viven ellos en Londres?","options":[],"answer":"¿Viven","acceptable_answers":["¿Viven","Viven"],"hint_pt":"Pergunta con 'ellos' usa '¿Viven?'","explanation_pt":"¿Viven + ellos?"},
    ]))

# ---------------- 4 ----------------
save(4, W("Misión: Café y Viaje",
    "Objetivo: simular un pedido en café y una situación de viaje.\nRegra: integre saudações, pedidos, preguntas e despedidas. Use 'Quisiera', '¿Podrías?', '¿Cuánto cuesta?', '¿Dónde está?'.\nErro comum: responder apenas com palavras isoladas.",
    "Responder com palavras isoladas em vez de frases completas.",
    [ex("Quisiera un café, por favor.","Eu gostaria de um café, por favor.","Pedido educado."),
     ex("¿Cuánto cuesta el boleto?","Quanto custa a passagem?","Pergunta de preço."),
     ex("¿Dónde está la parada de autobús?","Onde fica a parada de ônibus?","Pedir dirección.")],
    [
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha a frase de pedido.","prompt":"En un café, quieres pedir. Di:","options":["Quisiera un café, por favor.","Café para mí.","Dame café.","Quiero café ya."],"answer":"Quisiera un café, por favor.","acceptable_answers":[],"hint_pt":"Pedido educado.","explanation_pt":"Quisiera = eu gostaria."},
     {"kind":"fill_blank","phase":"practice","instruction_pt":"Complete a pergunta de preço.","prompt":"¿Cuánto ___ el boleto?","options":[],"answer":"cuesta","acceptable_answers":["cuesta"],"hint_pt":"Preço com 'cuesta'.","explanation_pt":"¿Cuánto cuesta?"},
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha a pergunta de direção.","prompt":"Necesitas la parada de autobús. Pregunta:","options":["¿Dónde está la parada de autobús?","Parada de autobús ¿dónde?","¿Está parada de autobús?"],"answer":"¿Dónde está la parada de autobús?","acceptable_answers":[],"hint_pt":"Pergunta con '¿Dónde está?'","explanation_pt":"¿Dónde está la parada de autobús?"},
     {"kind":"reorder","phase":"application","instruction_pt":"Ordene as palavras.","prompt":"Forme o pedido.","options":["Quisiera","un","té","por favor"],"answer":"Quisiera un té por favor","acceptable_answers":[],"hint_pt":"Pedido educado.","explanation_pt":"Quisiera un té, por favor."},
     {"kind":"translate","phase":"application","instruction_pt":"Traduza para o inglês.","prompt":"Onde fica a estação.","options":[],"answer":"¿Dónde está la estación.","acceptable_answers":["¿Dónde está la estación."],"hint_pt":"Use '¿Dónde está?'","explanation_pt":"Onde fica."},
     {"kind":"listen","phase":"application","instruction_pt":"Ouça e escreva a frase.","prompt":"Listen and type.","options":[],"answer":"¿Podrías ayudarme, por favor.","acceptable_answers":["¿Podrías ayudarme, por favor."],"hint_pt":"Comece con '¿Podrías'.","explanation_pt":"Pedido de ajuda.","audio_text":"¿Podrías ayudarme, por favor."},
     {"kind":"fill_blank","phase":"review","instruction_pt":"Complete a despedida.","prompt":"Gracias, ten un lindo ___.","options":[],"answer":"día","acceptable_answers":["día","Día"],"hint_pt":"Despedida comum.","explanation_pt":"Ten un lindo día = tenha um bom dia."},
    ]))

# ---------------- 5 ----------------
save(5, W("Números, Horas y Precios",
    "Objetivo: usar números, decir la hora y falar de preços.\nRegra: números cardinais y ordinais. La hora: 'Son las...' / 'Es la...'. Precios: '¿Cuánto cuesta?'.\nErro comum: esquecer o 'Son las' ou confundir 'o'clock'.",
    "Esquecer 'Son las' ao dizer a hora.",
    [ex("Son las cinco.","São cinco horas.","Hora em ponto."),
     ex("El boleto cuesta diez dólares.","O ingresso custa dez dólares.","Preço con 'cuesta'."),
     ex("Nos vemos a las ocho y media.","Nos encontramos às oito e meia.","Minutos con 'y media'.")],
    [
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha a forma correta da hora.","prompt":"___ las cinco.","options":["Son","Es","Son las","Es las"],"answer":"Son las","acceptable_answers":[],"hint_pt":"Use 'Son las' para a hora.","explanation_pt":"Son las = são."},
     {"kind":"fill_blank","phase":"practice","instruction_pt":"Complete com o número.","prompt":"El precio es ___ dólares.","options":[],"answer":"veinte","acceptable_answers":["veinte","20"],"hint_pt":"Número por extenso.","explanation_pt":"veinte = 20."},
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha a pergunta de preço.","prompt":"___ cuesta?","options":["¿Cuánto","¿Qué hora","¿Dónde","¿Quién"],"answer":"¿Cuánto","acceptable_answers":[],"hint_pt":"Preço usa '¿Cuánto'.","explanation_pt":"¿Cuánto cuesta? = Quanto custa?"},
     {"kind":"reorder","phase":"application","instruction_pt":"Ordene as palavras.","prompt":"Forme a frase da hora.","options":["media","ocho","Son","las","y"],"answer":"Son las ocho y media","acceptable_answers":[],"hint_pt":"Comece con 'Son las'.","explanation_pt":"Son las ocho y media."},
     {"kind":"translate","phase":"application","instruction_pt":"Traduza para o inglês.","prompt":"São três horas e quarto.","options":[],"answer":"Son las tres y cuarto.","acceptable_answers":["Son las tres y cuarto.","Son las tres quince."],"hint_pt":"Use 'y cuarto'.","explanation_pt":"Y cuarto = e quarto."},
     {"kind":"listen","phase":"application","instruction_pt":"Ouça e escreva a frase.","prompt":"Listen and type.","options":[],"answer":"El boleto cuesta quince dólares.","acceptable_answers":["El boleto cuesta 15 dólares."],"hint_pt":"Comece con 'El boleto cuesta'.","explanation_pt":"El boleto cuesta = o ingresso custa.","audio_text":"El boleto cuesta quince dólares."},
     {"kind":"fill_blank","phase":"review","instruction_pt":"Complete a pergunta de horário.","prompt":"___ hora es?","options":[],"answer":"¿Qué","acceptable_answers":["¿Qué","Qué"],"hint_pt":"Pergunta de hora começa com '¿Qué'.","explanation_pt":"¿Qué hora es?"},
    ]))

print("done ES 2-5")
