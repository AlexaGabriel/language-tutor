#!/usr/bin/env python3
"""Gera app/lessons_content/en/NN.json para as aulas 7-16 (EN)."""
import json
from pathlib import Path

OUT = Path("app/lessons_content/en")
OUT.mkdir(parents=True, exist_ok=True)

CONS = "Write two sentences of your own using today's pattern."

def EX(t, pt, note):
    return {"target_sentence": t, "portuguese_translation": pt, "usage_note": note}

def MC(phase, instruction, prompt, options, answer, hint, explanation, acc=None):
    return {"kind": "multiple_choice", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": options, "answer": answer, "acceptable_answers": acc or [], "hint_pt": hint, "explanation_pt": explanation}

def FB(phase, instruction, prompt, answer, hint, explanation, acc=None):
    return {"kind": "fill_blank", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": [], "answer": answer, "acceptable_answers": acc or [answer], "hint_pt": hint, "explanation_pt": explanation}

def RE(phase, instruction, prompt, options, answer, hint, explanation):
    return {"kind": "reorder", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": options, "answer": answer, "acceptable_answers": [], "hint_pt": hint, "explanation_pt": explanation}

def TR(phase, instruction, prompt, answer, hint, explanation, acc=None):
    return {"kind": "translate", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": [], "answer": answer, "acceptable_answers": acc or [answer], "hint_pt": hint, "explanation_pt": explanation}

def LI(phase, instruction, prompt, audio, answer, hint, explanation, acc=None):
    return {"kind": "listen", "phase": phase, "instruction_pt": instruction, "prompt": prompt, "options": [], "answer": answer, "acceptable_answers": acc or [answer], "hint_pt": hint, "explanation_pt": explanation, "audio_text": audio}

def L(idx, title, explanation, pitfall, examples, activities, consolidation):
    return {"title": title, "explanation_pt": explanation, "examples": examples, "common_pitfall_pt": pitfall, "activities": activities, "consolidation_prompt": consolidation, "source": "authored-v1"}

def save(idx, board):
    (OUT / f"{idx:02d}.json").write_text(json.dumps(board, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {idx:02d}: {board['title']}")

# ---------------- 7. Directions Around Town ----------------
save(7, L(7, "Directions Around Town",
    "Objetivo: pedir e dar direções na cidade.\nRegra: use 'Where is...?' para perguntar localização. Respostas usam 'It's...', 'on the corner', 'next to', 'across from', 'turn left/right', 'go straight'.\nErro comum: responder só com o nome do lugar em vez de uma direção completa com preposições de lugar.",
    "Responder apenas com o nome do lugar, sem preposição de lugar ou direção.",
    [EX("The bank is next to the park.", "O banco fica ao lado do parque.", "Preposição de lugar next to."), EX("Where is the supermarket?", "Onde fica o supermercado?", "Pergunta de localização."), EX("Turn left at the corner.", "Vire à esquerda na esquina.", "Direção com turn left.")],
    [MC("practice","Escolha a pergunta de localização.","___ is the post office?",["Where","What","When","Who"],"Where","Use Where para lugar.","Where is = onde fica."), FB("practice","Complete com a preposição.","It's ___ the corner.","on","Na esquina usa on.","on the corner = na esquina."), MC("practice","Escolha a direção.","___ straight.",["Go","Come","Walk to","Turn"],"Go","Siga em frente com go straight.","Go straight = siga em frente."), RE("application","Ordene as palavras.","Forme a direção.",["left","Turn","at","the","corner"],"Turn left at the corner","Comece com Turn.","Turn left at the corner."), TR("application","Traduza para o inglês.","Onde fica a farmácia?","Where is the pharmacy?","Use Where is.","Onde fica.",["Where is the pharmacy?","Where's the pharmacy?"]), LI("application","Ouça e escreva a frase.","Listen and type.","It's across from the school.","It's across from the school.","Comece com It's.","It's across from = fica em frente a."), FB("review","Complete a pergunta.","___ is the train station?","Where","Pergunta de localização.","Where is = onde fica.",["Where","where"])], CONS))

# ---------------- 8. Mini Review: Introductions & Daily Life ----------------
save(8, L(8, "Mini Review: Introductions & Daily Life",
    "Objetivo: integrar to be, cortesia e presente simples numa conversa completa de apresentação e rotina.\nRegra: combine saudações, apresentações (I'm..., This is...), rotinas (I wake up..., I go to...) e despedidas (Nice to meet you, See you).\nErro comum: misturar estruturas sem ligar os turnos da conversa; responder com frases soltas.",
    "Parar na primeira construção conhecida e não combinar vocabulário da unidade.",
    [EX("Nice to meet you.","Prazer em conhecê-lo.","Apresentação."), EX("I wake up at seven.","Eu acordo às sete.","Rotina com presente simples."), EX("See you later.","Até logo.","Despedida.")],
    [MC("practice","Escolha a saudação inicial.","You meet someone. Say:",["Hi!","Goodbye!","Sorry.","No."],"Hi!","Saudação informal.","Hi = oi."), FB("practice","Complete a apresentação.","___ name is Ana.","My","Possessivo my.","My name is = meu nome é."), MC("practice","Escolha a rotina.","She ___ at eight.",["wakes up","wake up","waking up","wakes"],"wakes up","Terceira pessoa com s.","She wakes up."), RE("application","Ordene as palavras.","Forme a despedida.",["you","later","See"],"See you later","Comece com See.","See you later."), TR("application","Traduza para o inglês.","Prazer em conhecê-la.","Nice to meet you.","Bloco pronto.","Apresentação.",["Nice to meet you.","Nice to meet you too."]), LI("application","Ouça e escreva a frase.","Listen and type.","I go to work at eight.","I go to work at eight.","Comece com I go.","I go to work = vou para o trabalho."), FB("review","Complete a despedida.","___ you soon.","See","Despedida ver em breve.","See you soon = até breve.",["See","see"])], CONS))

# ---------------- 9. Past Simple: Regular & Irregular Verbs ----------------
save(9, L(9, "Past Simple: Regular & Irregular Verbs",
    "Objetivo: usar o passado simples para ações concluídas.\nRegra: verbos regulares acrescentam -ed (walk → walked); irregulares mudam de forma (go → went, have → had). Negativa: did not + verbo base. Pergunta: Did + sujeito + verbo base?\nErro comum de brasileiro: usar 'did' com o verbo no passado (ex.: 'I did went') ou esquecer o -ed nos regulares.",
    "Usar did com o verbo já no passado (did went) ou esquecer o -ed.",
    [EX("I walked to school yesterday.","Eu caminhei para a escola ontem.","Regular com -ed."), EX("She went to the store.","Ela foi à loja.","Irregular go → went."), EX("Did they arrive on time?","Eles chegaram no horário?","Pergunta com Did.")],
    [MC("practice","Escolha o passado do verbo regular.","He ___ the door.",["opened","open","opens","opening"],"opened","Regular acrescenta -ed.","opened = abriu."), FB("practice","Complete o passado irregular.","She ___ home.","went","Irregular go → went.","went = foi."), MC("practice","Escolha a negativa.","I ___ not see him.",["did","does","do","is"],"did","Negativa com did not + base.","I did not see."), RE("application","Ordene as palavras.","Forme a pergunta.",["Did","you","sleep","well","?"],"Did you sleep well?","Comece com Did.","Did + you + sleep + well?"), TR("application","Traduza para o inglês.","Ela comprou um carro novo.","She bought a new car.","Irregular buy → bought.","Comprou.",["She bought a new car."]), LI("application","Ouça e escreva a frase.","Listen and type.","They arrived late.","They arrived late.","Comece com They arrived.","They arrived = eles chegaram."), FB("review","Complete a pergunta.","___ he call you?","Did","Pergunta com Did.","Did + he + call?",["Did","did"])], CONS))

# ---------------- 10. Travel, Food & Shopping Chunks ----------------
save(10, L(10, "Travel, Food & Shopping Chunks",
    "Objetivo: usar blocos prontos de viagem, comida e compras.\nRegra: trate cada expressão como um bloco: 'a cup of coffee', 'a bottle of water', 'how much does it cost', 'I'll take it'. Não monte palavra por palavra.\nErro comum: traduzir cada palavra separadamente em vez de usar o bloco pronto.",
    "Montar a expressão palavra por palavra em vez de usar o bloco pronto.",
    [EX("a cup of coffee","uma xícara de café","Bloco de quantidade."), EX("how much does it cost?","quanto custa isso?","Bloco de preço."), EX("I'll take it.","eu levo isso.","Bloco de compra.")],
    [MC("practice","Escolha o bloco de comida.","___ of coffee",["A cup","A glass","A bottle","A plate"],"A cup","Bloco de café.","A cup of coffee."), FB("practice","Complete o bloco de preço.","___ does it cost?","How much","Bloco de preço.","How much does it cost?"), MC("practice","Escolha o bloco de compra.","___ take it.",["I'll","I will","I take","Taking"],"I'll","Bloco de compra.","I'll take it."), RE("application","Ordene as palavras.","Forme a frase de compra.",["take","I'll","it"],"I'll take it","Comece com I'll.","I'll take it."), TR("application","Traduza para o inglês.","Uma garrafa de água, por favor.","A bottle of water, please.","Bloco de quantidade.","Garrafa de água.",["A bottle of water, please."]), LI("application","Ouça e escreva a frase.","Listen and type.","How much does it cost?","How much does it cost?","Comece com How much.","Pergunta de preço."), FB("review","Complete o bloco.","___ of water","A bottle","Bloco de quantidade.","A bottle of water.",["A bottle","a bottle"])], CONS))

# ---------------- 11. Comparatives, Superlatives & Connectors ----------------
save(11, L(11, "Comparatives, Superlatives & Connectors",
    "Objetivo: comparar coisas e usar conectores.\nRegra: comparativos curtos acrescentam -er (big → bigger); longos usam more (beautiful → more beautiful). Superlativos usam the + -est / the most. Conectores: and, but, because, so.\nErro comum: usar more com adjetivos curtos (ex.: 'more big') ou esquecer o the no superlativo.",
    "Usar more com adjetivos curtos ou esquecer the no superlativo.",
    [EX("This car is faster than that one.","Este carro é mais rápido que aquele.","Comparativo curto -er."), EX("She is the tallest in the class.","Ela é a mais alta da turma.","Superlativo the + -est."), EX("It's expensive but useful.","É caro, mas útil.","Conector but.")],
    [MC("practice","Escolha o comparativo.","She is ___ than me.",["taller","more tall","tallest","tall"],"taller","Adjetivo curto + -er.","taller = mais alto."), FB("practice","Complete o superlativo.","It is the ___ city.","biggest","Superlativo the + -est.","the biggest = o maior."), MC("practice","Escolha o conector.","I like tea, ___ I don't like coffee.",["but","and","because","so"],"but","Contraste com but.","but = mas."), RE("application","Ordene as palavras.","Forme a comparação.",["than","faster","is","This","car"],"This car is faster than","Comece com This.","This car is faster than that one."), TR("application","Traduza para o inglês.","É o mais bonito da cidade.","It is the most beautiful in the city.","Superlativo the most.","Mais bonito.",["It is the most beautiful in the city."]), LI("application","Ouça e escreva a frase.","Listen and type.","It's bigger than my house.","It's bigger than my house.","Comece com It's.","Comparativo com than."), FB("review","Complete o conector.","I'm tired, ___ I sleep.","so","Consequência com so.","so = então.",["so","So"])], CONS))

# ---------------- 12. Weekend Trip Story Mission ----------------
save(12, L(12, "Weekend Trip Story Mission",
    "Objetivo: contar uma história de viagem usando passado simples e blocos de viagem.\nRegra: integre passado simples (went, stayed, saw) com chunks de viagem (train station, hotel room, bus ticket). Conte em sequência: chegada → ação → despedida.\nErro comum: usar presente simples para narrar fatos passados.",
    "Usar presente simples para narrar fatos passados.",
    [EX("We went to the beach.","Nós fomos à praia.","Passado simples go → went."), EX("I stayed at a hotel.","Eu fiquei em um hotel.","Passado simples stay → stayed."), EX("We saw the museum.","Nós vimos o museu.","Passado simples see → saw.")],
    [MC("practice","Escolha o verbo no passado.","They ___ to Paris.",["went","go","goes","going"],"went","Irregular go → went.","went = foram."), FB("practice","Complete o verbo no passado.","She ___ a room.","booked","Regular book → booked.","booked = reservou."), MC("practice","Escolha o chunk de viagem.","___ ticket",["A bus","A car","A house","A cat"],"A bus","Bloco de viagem.","A bus ticket."), RE("application","Ordene as palavras.","Forme a frase da viagem.",["went","We","to","the","beach"],"We went to the beach","Comece com We.","We went to the beach."), TR("application","Traduza para o inglês.","Fiquei em um hotel.","I stayed at a hotel.","Passado simples stay → stayed.","Fiquei.",["I stayed at a hotel."]), LI("application","Ouça e escreva a frase.","Listen and type.","They saw the museum.","They saw the museum.","Comece com They saw.","Eles viram o museu."), FB("review","Complete a pergunta.","___ they enjoy the trip?","Did","Pergunta com Did.","Did + they + enjoy?",["Did","did"])], CONS))

# ---------------- 13. Hotel Check-in & Travel Problems ----------------
save(13, L(13, "Hotel Check-in & Travel Problems",
    "Objetivo: fazer check-in em hotel e resolver problemas de viagem.\nRegra: use 'I have a reservation', 'Can I check in?', 'Where is...?', 'There is a problem with...'. Frases completas e educadas.\nErro comum: dizer apenas 'room' ou 'problem' em vez de explicar com frase completa.",
    "Dizer apenas palavras isoladas em vez de explicar com frase completa.",
    [EX("I have a reservation.","Eu tenho uma reserva.","Check-in no hotel."), EX("There is a problem with my room.","Há um problema com meu quarto.","Reportar problema."), EX("Can I check in, please?","Posso fazer o check-in, por favor?","Pedido de check-in.")],
    [MC("practice","Escolha a frase de reserva.","___ a reservation.",["I have","I has","I having","I have a"],"I have a","Check-in com reserva.","I have a reservation."), FB("practice","Complete o check-in.","___ I check in?","Can","Pedir permissão com Can.","Can I check in?"), MC("practice","Escolha a frase de problema.","___ a problem with my room.",["There is","There are","It is","I is"],"There is","Existência com There is.","There is a problem."), RE("application","Ordene as palavras.","Forme o pedido de check-in.",["in","check","I","Can","?"],"Can I check in?","Comece com Can.","Can I check in?"), TR("application","Traduza para o inglês.","Onde fica o elevador?","Where is the elevator?","Pergunta de localização.","Onde fica.",["Where is the elevator?"]), LI("application","Ouça e escreva a frase.","Listen and type.","There is a problem with my room.","There is a problem with my room.","Comece com There is.","Reportar problema no quarto."), FB("review","Complete a pergunta.","___ your name, please?","What's","Pedir nome no check-in.","What's your name?",["What's","what's"])], CONS))

# ---------------- 14. Health & Body Basics ----------------
save(14, L(14, "Health & Body Basics",
    "Objetivo: falar do corpo e da saúde.\nRegra: use 'I have...' / 'My ... hurts' para dor. Partes do corpo: head, stomach, back, hand. Pergunte 'What's wrong?' / 'Where does it hurt?'.\nErro comum: dizer 'my head is pain' em vez de 'my head hurts' ou 'I have a headache'.",
    "Dizer 'my head is pain' em vez de 'my head hurts' ou 'I have a headache'.",
    [EX("My head hurts.","Minha cabeça doi.","Dor com hurts."), EX("I have a stomachache.","Estou com dor de estômago.","Dor com a stomachache."), EX("Where does it hurt?","Onde doi?","Perguntar local da dor.")],
    [MC("practice","Escolha a frase de dor.","My ___ hurts.",["head","heads","a head","the head"],"head","Parte do corpo possessiva.","My head hurts."), FB("practice","Complete a dor.","I have a ___.","headache","Dor de cabeça.","I have a headache."), MC("practice","Escolha a pergunta de dor.","___ does it hurt?",["Where","When","Why","Who"],"Where","Local da dor com Where.","Where does it hurt?"), RE("application","Ordene as palavras.","Forme a frase de dor.",["hurts","back","My"],"My back hurts","Comece com My.","My back hurts."), TR("application","Traduza para o inglês.","Estou com dor de estômago.","I have a stomachache.","Bloco de dor.","Dor de estômago.",["I have a stomachache."]), LI("application","Ouça e escreva a frase.","Listen and type.","Where does it hurt?","Where does it hurt?","Comece com Where.","Pergunta de dor."), FB("review","Complete a parte do corpo.","My ___ hurts.","stomach","Parte do corpo.","My stomach hurts.",["stomach","Stomach"])], CONS))

# ---------------- 15. Making Plans & Invitations ----------------
save(15, L(15, "Making Plans & Invitations",
    "Objetivo: fazer planos e convites.\nRegra: use 'Do you want to...?' / 'Would you like to...?' para convidar. Responda 'Yes, I'd love to' ou 'Sorry, I can't'. Use 'Let's...' para sugerir.\nErro comum: responder apenas 'yes' ou 'no' sem completar a frase educadamente.",
    "Responder apenas sim/não sem completar a frase educadamente.",
    [EX("Would you like to come?","Você gostaria de vir?","Convite com would you like."), EX("Let's meet at six.","Vamos nos encontrar às seis.","Sugestão com let's."), EX("Sorry, I can't.","Desculpe, eu não posso.","Recusa educada.")],
    [MC("practice","Escolha o convite.","___ you like to come?",["Would","Do","Can","Will"],"Would","Convite com would you like.","Would you like to come?"), FB("practice","Complete a sugestão.","___ meet at six.","Let's","Sugestão com let's.","Let's meet at six."), MC("practice","Escolha a recusa educada.","___ , I can't.",["Sorry","Yes","No","Please"],"Sorry","Recusa com sorry.","Sorry, I can't."), RE("application","Ordene as palavras.","Forme o convite.",["to","come","like","Would","you","?"],"Would you like to come?","Comece com Would.","Would you like to come?"), TR("application","Traduza para o inglês.","Você quer sair hoje à noite?","Do you want to go out tonight?","Convite com do you want.","Sair hoje à noite.",["Do you want to go out tonight?"]), LI("application","Ouça e escreva a frase.","Listen and type.","Sorry, I can't.","Sorry, I can't.","Comece com Sorry.","Recusa educada."), FB("review","Complete a resposta aceitante.","___ , I'd love to.","Yes","Aceitação com yes.","Yes, I'd love to.",["Yes","yes"])], CONS))

# ---------------- 16. Mini Review: Travel & Plans ----------------
save(16, L(16, "Mini Review: Travel & Plans",
    "Objetivo: integrar direção, hotel, saúde e convites numa situação de viagem completa.\nRegra: combine pedidos de direção, check-in, partes do corpo e convites em uma narrativa curta de viagem.\nErro comum: não conectar as situações da viagem em uma sequência lógica.",
    "Não conectar as situações da viagem em uma sequência lógica.",
    [EX("Where is the hotel?","Onde fica o hotel?","Direção de viagem."), EX("I have a reservation.","Eu tenho uma reserva.","Check-in no hotel."), EX("Would you like to come?","Você gostaria de vir?","Convite de viagem.")],
    [MC("practice","Escolha a direção do hotel.","___ is the hotel?",["Where","What","When","Who"],"Where","Localização com Where.","Where is the hotel?"), FB("practice","Complete a reserva.","I have a ___.","reservation","Bloco de reserva.","I have a reservation."), MC("practice","Escolha o convite.","___ you like to join us?",["Would","Do","Can","Will"],"Would","Convite com would you like.","Would you like to join us?"), RE("application","Ordene as palavras.","Forme a frase de viagem.",["we","went","to","the","beach"],"We went to the beach","Comece com We.","We went to the beach."), TR("application","Traduza para o inglês.","Onde fica o quarto?","Where is the room?","Pergunta de localização.","Onde fica.",["Where is the room?"]), LI("application","Ouça e escreva a frase.","Listen and type.","Let's meet at six.","Let's meet at six.","Comece com Let's.","Sugestão de encontro."), FB("review","Complete a recusa.","___ , I can't.","Sorry","Recusa com sorry.","Sorry, I can't.",["Sorry","sorry"])], CONS))

print("done 7-16")
