#!/usr/bin/env python3
"""Gera app/lessons_content/es/NN.json (ES) - aulas 1-5."""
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

# ---------------- 1 ----------------
save(1, W("Verbo Ser/Estar y Pronombres Personales",
    "Objetivo: dominar ser/estar, pronombres personales y frases básicas.\nRegra: en español no se separa el verbo; usamos soy, eres, es, somos, sois, son. Para negar, no + verbo.\nErro comum de brasileiro: confundir ser y estar o repetir el verbo.",
    "Confundir ser y estar o repetir el verbo dos veces.",
    [("Yo soy estudiante.","Eu sou estudante.","Afirmativa con yo soy."),
     ("Ella no está cansada.","Ela não está cansada.","Negativa con no + está."),
     ("¿Están ellos listos?","Eles estão prontos?","Pregunta con inversión.")],
    [
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha a opção correta.","prompt":"___ de Brasil.","options":["Soy","Es","Eres","Somos"],"answer":"Soy","acceptable_answers":[],"hint_pt":"Com 'yo' use 'soy'.","explanation_pt":"Yo soy = eu sou."},
     {"kind":"fill_blank","phase":"practice","instruction_pt":"Complete a frase.","prompt":"Ella ___ profesora.","options":[],"answer":"es","acceptable_answers":["es"],"hint_pt":"Tercera persona usa 'es'.","explanation_pt":"Ella es = ela é."},
     {"kind":"multiple_choice","phase":"practice","instruction_pt":"Escolha a negativa.","prompt":"Ellos son felices. (negativa)","options":["Ellos no son felices.","Ellos son no felices.","Ellos son felices no."],"answer":"Ellos no son felices.","acceptable_answers":[],"hint_pt":"Niegue con 'no'.","explanation_pt":"Ellos son → ellos no son."},
     {"kind":"reorder","phase":"application","instruction_pt":"Ordene as palavras.","prompt":"Forme la pregunta.","options":["¿Están","ellos","listos","?"],"answer":"¿Están ellos listos?","acceptable_answers":[],"hint_pt":"Invierta verbo y sujeto.","explanation_pt":"¿Están + ellos + listos?"},
     {"kind":"translate","phase":"application","instruction_pt":"Traduza para o inglês.","prompt":"Nós somos amigos.","options":[],"answer":"Nosotros somos amigos.","acceptable_answers":["Nosotros somos amigos.","Somos amigos."],"hint_pt":"Use 'nosotros' + 'somos'.","explanation_pt":"Nosotros somos = nós somos/estamos."},
     {"kind":"listen","phase":"application","instruction_pt":"Ouça e escreva a frase.","prompt":"Listen and type.","options":[],"answer":"Él es mi amigo.","acceptable_answers":["Él es mi amigo."],"hint_pt":"Comece com 'Él es'.","explanation_pt":"Él es = ele é/está.","audio_text":"Él es mi amigo."},
     {"kind":"fill_blank","phase":"review","instruction_pt":"Complete a pergunta.","prompt":"___ ella tu hermana?","options":[],"answer":"Es","acceptable_answers":["Es","es"],"hint_pt":"Pergunta con 'ella' usa 'Es'.","explanation_pt":"Es + ella?"},
    ]))

print("done ES 1")
