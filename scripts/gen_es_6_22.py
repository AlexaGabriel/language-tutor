#!/usr/bin/env python3
"""Gera app/lessons_content/es/NN.json (ES) - aulas 6-22."""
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

def MC(p, ins, pr, opts, ans, h="", e=""):
    return {"kind":"multiple_choice","phase":p,"instruction_pt":ins,"prompt":pr,"options":opts,"answer":ans,"acceptable_answers":[],"hint_pt":h,"explanation_pt":e}
def FB(p, ins, pr, ans, h="", e="", acc=None):
    return {"kind":"fill_blank","phase":p,"instruction_pt":ins,"prompt":pr,"options":[],"answer":ans,"acceptable_answers":acc or [ans],"hint_pt":h,"explanation_pt":e}
def RE(p, ins, pr, opts, ans, h="", e=""):
    return {"kind":"reorder","phase":p,"instruction_pt":ins,"prompt":pr,"options":opts,"answer":ans,"acceptable_answers":[],"hint_pt":h,"explanation_pt":e}
def TR(p, ins, pr, ans, h="", e="", acc=None):
    return {"kind":"translate","phase":p,"instruction_pt":ins,"prompt":pr,"options":[],"answer":ans,"acceptable_answers":acc or [ans],"hint_pt":h,"explanation_pt":e}
def LI(p, ins, pr, au, ans, h="", e="", acc=None):
    return {"kind":"listen","phase":p,"instruction_pt":ins,"prompt":pr,"options":[],"answer":ans,"acceptable_answers":acc or [ans],"hint_pt":h,"explanation_pt":e,"audio_text":au}

# 6. En el Café: Pedir Comida
save(6, W("En el Café: Pedir Comida",
    "Objetivo: hacer pedidos en un café usando ser/estar, cortesía y presente simple.\nRegra: use 'Quisiera', '¿Podrías?', '¿Me puede traer?'. Añada 'por favor'.\nErro comum: responder apenas com o nome do item em vez de frase educada.",
    "Responder apenas com o nome do item em vez de frase completa e educada.",
    [ex("Quisiera un sándwich, por favor.","Eu gostaria de um sanduíche, por favor.","Pedido educado con quisiera."),
     ex("¿Me puede traer el menú, por favor?","Você pode me trazer o cardápio, por favor?","Pedir el menú."),
     ex("¿Cuánto cuesta el pastel?","Quanto custa o bolo?","Perguntar preço de un ítem.")],
    [MC("practice","Escolha a frase de pedido educada.","Quieres agua. Di:","Quisiera agua, por favor.",["Quisiera agua, por favor.","Agua para mí.","Dame agua.","Quiero agua ya."],"Use quisiera + por favor.","Quisiera = eu gostaria."),
     FB("practice","Complete o pedido.","___ un café, por favor.","Quisiera","","Comece con Quisiera.","Quisiera un café."),
     MC("practice","Escolha a pergunta do cardápio.","___ el menú, por favor?","¿Me puede traer",["¿Me puede traer","Dame","Quiero","Traiga"],"¿Me puede traer el menú, por favor?","Pedir algo usa ¿me puede traer?.","¿Me puede traer = você pode me trazer."),
     RE("application","Ordene as palavras.","Forme o pedido.","Quisiera un té por favor",["Quisiera","un","té","por favor"],"","Comece con Quisiera.","Quisiera un té, por favor."),
     TR("application","Traduza para o inglês.","Posso ter a conta, por favor?","¿Puedo tener la cuenta, por favor?","","Use cuenta.","La cuenta = a conta.",["¿Puedo tener la cuenta, por favor?"]),
     LI("application","Ouça e escreva a frase.","Listen and type.","Quisiera un sándwich, por favor.","Quisiera un sándwich, por favor.","","Comece com Quisiera.","Pedido de sanduíche."),
     FB("review","Complete a resposta do garçom.","___ algo más?","¿Quiere","","Pergunta se quer mais algo.","¿Quiere algo más?")]))

# 7. Direcciones en la Ciudad
save(7, W("Direcciones en la Ciudad",
    "Objetivo: pedir y dar direcciones na ciudad.\nRegra: use '¿Dónde está...?' para perguntar localização. Respostas: 'Está...', 'en la esquina', 'al lado de', 'al frente de', 'gire a la izquierda/derecha', 'siga recto'.\nErro comum: responder só com o nome do lugar em vez de dirección completa.",
    "Responder apenas com o nome do lugar, sem preposição de lugar o dirección.",
    [ex("El banco está al lado del parque.","O banco fica ao lado do parque.","Preposición de lugar al lado de."),
     ex("¿Dónde está el supermercado?","Onde fica o supermercado?","Pergunta de localización."),
     ex("Gire a la izquierda en la esquina.","Vire à esquerda na esquina.","Dirección con gire a la izquierda.")],
    [MC("practice","Escolha a pergunta de localización.","___ la oficina de correos.","¿Dónde está",["¿Dónde está","¿Qué","¿Cuándo","¿Quién"],"Use ¿Dónde está para lugar.","¿Dónde está = onde fica."),
     FB("practice","Complete com a preposição.","Está ___ la esquina.","en","","Na esquina usa en.","en la esquina = na esquina."),
     MC("practice","Escolha a dirección.","___ recto.","Siga",["Siga","Venga","Camine a","Gire"],"Siga em frente con siga recto.","Siga recto = siga em frente."),
     RE("application","Ordene as palabras.","Forme la dirección.","Gire a la izquierda en la esquina",["gire","a","la","izquierda","en","la","esquina"],"","Comece con Gire.","Gire a la izquierda en la esquina."),
     TR("application","Traduza para o inglês.","Onde fica a farmácia?","¿Dónde está la farmacia?","","Use ¿Dónde está?.","Onde fica.",["¿Dónde está la farmacia?","¿Dónde está la farmacia?"]),
     LI("application","Ouça e escreva a frase.","Listen and type.","Está al frente de la escuela.","Está al frente de la escuela.","","Comece con Está.","Está al frente de = fica em frente a."),
     FB("review","Complete a pergunta.","___ la estación de tren.","¿Dónde está","","Pergunta de localización.","¿Dónde está = onde fica.")]))

# 8. Mini repaso: Presentaciones y Vida Diaria
save(8, W("Mini repaso: Presentaciones y Vida Diaria",
    "Objetivo: integrar ser/estar, cortesía y presente simple numa conversa completa.\nRegra: combine saudações, apresentações (Soy..., Este es...), rotinas (Me despierto..., Voy a...) e despedidas (Mucho gusto, Hasta luego).\nErro comum: misturar estructuras sin ligar los turnos de la conversación.",
    "Parar na primeira construção conhecida e não combinar vocabulário da unidade.",
    [ex("Mucho gusto.","Prazer em conhecê-lo.","Apresentación."),
     ex("Me despierto a las siete.","Eu acordo às sete.","Rotina con presente simple."),
     ex("Hasta luego.","Até logo.","Despedida.")],
    [MC("practice","Escolha a saudação inicial.","Conoces a alguien. Di:","¡Hola!",["¡Hola!","Adiós!","Lo siento.","No."],"Saudação informal.","¡Hola! = olá."),
     FB("practice","Complete a apresentación.","___ nombre es Ana.","Mi","","Possessivo mi.","Mi nombre es = meu nome é."),
     MC("practice","Escolha a rotina.","Ella ___ a las ocho.","despierta",["despierta","despiertan","despiertas","despierto"],"Tercera persona con s.","Ella despierta."),
     RE("application","Ordene as palavras.","Forme la despedida.","Hasta luego",["Hasta","luego"],"","Comece con Hasta.","Hasta luego."),
     TR("application","Traduza para o inglês.","Prazer em conhecê-la.","Mucho gusto.","","Bloco pronto.","Apresentación.",["Mucho gusto.","Mucho gusto también."]),
     LI("application","Ouça e escreva a frase.","Listen and type.","Voy al trabajo a las ocho.","Voy al trabajo a las ocho.","","Comece com Voy al.","Voy al trabajo = vou para o trabalho."),
     FB("review","Complete a despedida.","___ pronto.","Hasta","","Despedida ver em breve.","Hasta pronto = até breve.",["Hasta","hasta"])])

# 9. Pasado Simple: Regulares e Irregulares
save(9, W("Pasado Simple: Regulares e Irregulares",
    "Objetivo: usar o pasado simples para ações concluídas.\nRegra: verbos regulares acrescentan -ed; irregulares mudam de forma (ir → fue, tener → tuvo). Negativa: did not + verbo base. Pergunta: Did + sujeito + verbo base?\nErro comum de brasileiro: usar 'did' com o verbo já no passado.",
    "Usar did com o verbo já no passado (did went) ou esquecer o -ed.",
    [ex("Caminé a la escuela ayer.","Eu caminhei para a escola ontem.","Regular con -ed."),
     ex("Ella fue a la tienda.","Ela foi à loja.","Irregular ir → fue."),
     ex("¿Llegaron ellos a tiempo?","Eles chegaram no horário?","Pergunta con Did.")],
    [MC("practice","Escolha o passado do verbo regular.","Él ___ la puerta.","abrió",["abrió","abre","abriendo","abre"],"Regular acrescenta -ed.","abrió = abriu."),
     FB("practice","Complete o passado irregular.","Ella ___ a casa.","fue","","Irregular ir → fue.","fue = foi."),
     MC("practice","Escolha a negativa.","Yo ___ no lo vi.","did",["did","hizo","tiene","es"],"Negativa com did not + base.","Yo did not vi."),
     RE("application","Ordene as palavras.","Forme la pregunta.","¿Durmió bien usted?",["¿Durmió","bien","usted","?"],"","Comece con ¿Durmió?.","¿Durmió + bien + usted?"),
     TR("application","Traduza para o inglés.","Ella compró un carro nuevo.","Ella compró un carro nuevo.","","Irregular comprar → compró.","Comprou.",["Ella compró un carro nuevo."]),
     LI("application","Ouça e escreva a frase.","Listen and type.","Ellos llegaron tarde.","Ellos llegaron tarde.","","Comece con Ellos llegaron.","Ellos llegaron = eles chegaram."),
     FB("review","Complete a pregunta.","___ él te llamó?","¿Llamó","","Pergunta con Did.","¿Llamó + él + te + llamó?",["¿Llamó","Llamó"])]))

# 10. Viajes, Comida y Compras
save(10, W("Viajes, Comida y Compras",
    "Objetivo: usar blocos prontos de viagem, comida e compras.\nRegra: trate cada expressão como um bloco: 'una taza de café', 'una botella de agua', '¿cuánto cuesta?', 'lo tomaré'. Não monte palavra por palavra.\nErro comum: traduzir cada palavra separadamente.",
    "Montar a expressão palavra por palavra em vez de usar o bloco pronto.",
    [ex("una taza de café","uma xícara de café","Bloco de quantidade."),
     ex("¿cuánto cuesta?","quanto custa?","Bloco de preço."),
     ex("lo tomaré","eu levo isso","Bloco de compra.")],
    [MC("practice","Escolha o bloco de comida.","___ de café","Una taza",["Una taza","Un vaso","Una botella","Un plato"],"Bloco de café.","Una taza de café."),
     FB("practice","Complete o bloco de preço.","___ cuesta","¿Cuánto","","Bloco de preço.","¿Cuánto cuesta?"),
     MC("practice","Escolha o bloco de compra.","___ lo tomaré","Yo",["Yo","Él","Nosotros","Ellos"],"Bloco de compra.","Yo lo tomaré."),
     RE("application","Ordene as palavras.","Forme a frase de compra.","Lo tomaré",["lo","tomaré"],"","Comece com Lo.","Lo tomaré."),
     TR("application","Traduza para o inglês.","Uma garrafa de água, por favor.","Una botella de agua, por favor.","","Bloco de quantidade.","Garrafa de água.",["Una botella de agua, por favor."]),
     LI("application","Ouça e escreva a frase.","Listen and type.","¿Cuánto cuesta?","¿Cuánto cuesta?","","Comece con ¿Cuánto.","Pergunta de preço."),
     FB("review","Complete o bloco.","___ de agua","Una botella","","Bloco de quantidade.","Una botella de agua.",["Una botella","una botella"])]))

# 11. Comparativos, Superlativos y Conectores
save(11, W("Comparativos, Superlativos y Conectores",
    "Objetivo: comparar coisas e usar conectores.\nRegra: comparativos curtos usam -er (más... que); longos usan más + adjetivo + que. Superlativos: el/la más + adjetivo. Conectores: y, pero, porque, así que.\nErro comum: usar más con adjetivos cortos o esquecer el/la no superlativo.",
    "Usar más con adjetivos curtos ou esquecer el/la no superlativo.",
    [ex("Este coche es más rápido que aquel.","Este carro é mais rápido que aquele.","Comparativo más... que."),
     ex("Ella es la más alta de la clase.","Ela é a mais alta da turma.","Superlativo el/la + más."),
     ex("Es caro pero útil.","É caro, mas útil.","Conector pero.")],
    [MC("practice","Escolha o comparativo.","Ella es ___ que yo.","más alta",["más alta","más altas","alta","altas"],"Adjetivo con más + que.","más alta = mais alta."),
     FB("practice","Complete o superlativo.","Es la ___ ciudad.","más grande",["más grande","más grandes","grande","grandes"],"Superlativo el/la + más.","la más grande = a maior."),
     MC("practice","Escolha o conector.","Me gusta el té, ___ no me gusta el café.","pero",["pero","y","porque","así que"],"Contraste con pero.","pero = mas."),
     RE("application","Ordene as palabras.","Forme a comparação.","Este coche es más rápido que aquel",["Este","coche","es","más","rápido","que","aquel"],"","Comece con Este.","Este coche es más rápido que aquel."),
     TR("application","Traduza para o inglês.","É o mais bonito da cidade.","Es el más bonito de la ciudad.","","Superlativo el más.","Mais bonito.",["Es el más bonito de la ciudad."]),
     LI("application","Ouça e escreva a frase.","Listen and type.","Es más grande que mi casa.","Es más grande que mi casa.","","Comece con Es más.","Comparativo con que."),
     FB("review","Complete o conector.","Estoy cansado, ___ duermo.","así que",["así que","pero","y","porque"],"Consequência con así que.","así que = então.",["así que","Así que"])])

# 12. Misión: Historia de un Viaje
save(12, W("Misión: Historia de un Viaje",
    "Objetivo: contar uma história de viagem usando pasado simples e blocos de viagem.\nRegra: integre pasado simples (fui, me quedé, vi) con chunks de viaje (estación de tren, habitación de hotel, boleto de autobús). Conte em sequência: chegada → ação → despedida.\nErro comum: usar presente simples para narrar fatos passados.",
    "Usar presente simples para narrar fatos passados.",
    [ex("Fuimos a la playa.","Nós fomos à praia.","Pasado simples ir → fui/fuimos."),
     ex("Me quedé en un hotel.","Eu fiquei em um hotel.","Pasado simples quedar → me quedé."),
     ex("Vimos el museo.","Nós vimos o museu.","Pasado simples ver → vimos.")],
    [MC("practice","Escolha o verbo no pasado.","Ellos ___ a París.","fueron",["fueron","van","va","yendo"],"Irregular ir → fueron.","fueron = foram."),
     FB("practice","Complete o verbo no pasado.","Ella ___ una habitación.","reservó",["reservó","reserva","reservando","reserva"],"Regular reservar → reservó.","reservó = reservou."),
     MC("practice","Escolha o chunk de viagem.","___ boleto","Un boleto de autobús",["Un boleto de autobús","Un coche","Una casa","Un gato"],"Bloco de viagem.","Un boleto de autobús."),
     RE("application","Ordene as palabras.","Forme a frase da viagem.","Fuimos a la playa",["Fuimos","a","la","playa"],"","Comece con Fuimos.","Fuimos a la playa."),
     TR("application","Traduza para o inglês.","Fiquei em um hotel.","Me quedé en un hotel.","","Pasado simples quedar → me quedé.","Fiquei.",["Me quedé en un hotel."]),
     LI("application","Ouça e escreva a frase.","Listen and type.","Ellos vieron el museo.","Ellos vieron el museo.","","Comece con Ellos vieron.","Ellos vieron = eles viram."),
     FB("review","Complete a pergunta.","___ disfrutaron el viaje?","¿Disfrutaron",["¿Disfrutaron","Disfrutaron"],"Pergunta con Did.":"¿Disfrutaron + ellos + el viaje?",["¿Disfrutaron","Disfrutaron"])]))

# 13. Check-in en el Hotel y Problemas de Viaje
save(13, W("Check-in en el Hotel y Problemas de Viaje",
    "Objetivo: fazer check-in em hotel e resolver problemas de viagem.\nRegra: use 'Tengo una reserva', '¿Puedo hacer el check-in?', '¿Dónde está...?', 'Hay un problema con...'. Frases completas y educadas.\nErro comum: decir solo 'habitación' o 'problema' en vez de explicar con frase completa.",
    "Decir solo palabras aisladas en vez de explicar con frase completa.",
    [ex("Tengo una reserva.","Eu tenho uma reserva.","Check-in no hotel."),
     ex("Hay un problema con mi habitación.","Há um problema com meu quarto.","Reportar problema."),
     ex("¿Puedo hacer el check-in, por favor?","Posso fazer o check-in, por favor?","Pedido de check-in.")],
    [MC("practice","Escolha a frase de reserva.","___ una reserva.","Tengo",["Tengo","Tiene","Tengo una","Tengo una reserva"],"Tengo una reserva = eu tenho uma reserva."),
     FB("practice","Complete o check-in.","___ puedo hacer el check-in?","¿Puedo","","Pedir permissão con ¿Puedo?.","¿Puedo hacer el check-in?"),
     MC("practice","Escolha a frase de problema.","___ un problema con mi habitación.","Hay",["Hay","Hay un","Hay una","Hay unos"],"Hay un problema = há um problema."),
     RE("application","Ordene as palabras.","Forme o pedido de check-in.","¿Puedo hacer el check-in?",["¿Puedo","hacer","el","check-in","?"],"","Comece con ¿Puedo.","¿Puedo hacer el check-in?"),
     TR("application","Traduza para o inglês.","Onde fica o elevador?","¿Dónde está el ascensor?","","Pergunta de localización.","Onde fica.",["¿Dónde está el ascensor?"]),
     LI("application","Ouça e escreva a frase.","Listen and type.","Hay un problema con mi habitación.","Hay un problema con mi habitación.","","Comece con Hay un.","Reportar problema no quarto."),
     FB("review","Complete a pergunta.","___ su nombre, por favor?","¿Cuál es",["¿Cuál es","Cuál es"],"Pedir nome no check-in.","¿Cuál es su nombre?",["¿Cuál es","Cuál es"])])

# 14. Salud y Partes del Cuerpo
save(14, W("Salud y Partes del Cuerpo",
    "Objetivo: falar do corpo e da saúde.\nRegra: use 'Tengo...' / 'Me duele...' para dor. Partes do cuerpo: cabeza, estómago, espalda, mano. Pregunte '¿Qué te pasa?' / '¿Dónde te duele?'.\nErro comum: decir 'mi cabeza es dolor' em vez de 'me duele la cabeza' o 'tengo dolor de cabeza'.",
    "Dizer 'mi cabeza es dolor' em vez de 'me duele la cabeza' o 'tengo dolor de cabeza'.",
    [ex("Me duele la cabeza.","Minha cabeça doi.","Dor con me duele."),
     ex("Tengo dolor de estómago.","Estou com dor de estômago.","Dor con tengo dolor de."),
     ex("¿Dónde te duele?","Onde doi?","Perguntar local da dor.")],
    [MC("practice","Escolha a frase de dor.","Me duele la ___.","cabeza",["cabeza","cabezas","la cabeza","una cabeza"],"Parte del cuerpo possessiva.","Me duele la cabeza."),
     FB("practice","Complete a dor.","Tengo ___.","dolor de cabeza",["dolor de cabeza","dolor de cabeza","dolor","cabeza"],"Dor de cabeça.","Tengo dolor de cabeza."),
     MC("practice","Escolha a pergunta de dor.","___ te duele?","¿Dónde",["¿Dónde","¿Cuándo","¿Por qué","¿Quién"],"Local da dor con ¿Dónde.","¿Dónde te duele?"),
     RE("application","Ordene as palabras.","Forme la frase de dolor.","Me duele la espalda",["me","duele","la","espalda"],"","Comece con Me.","Me duele la espalda."),
     TR("application","Traduza para o inglés.","Estou com dor de estômago.","Tengo dolor de estómago.","","Bloco de dor.","Dor de estômago.",["Tengo dolor de estómago."]),
     LI("application","Ouça e escreva a frase.","Listen and type.","¿Dónde te duele?","¿Dónde te duele?","","Comece con ¿Dónde.","Pergunta de dor."),
     FB("review","Complete a parte do cuerpo.","Me duele la ___.","estómago",["estómago","estómagos","la estómago","una estómago"],"Parte del cuerpo.","Me duele el estómago.",["estómago","Estómago"])])

# 15. Planes e Invitaciones
save(15, W("Planes e Invitaciones",
    "Objetivo: fazer planos e convites.\nRegra: use '¿Quieres...?' / '¿Te gustaría...?' para convidar. Responda 'Sí, me encantaría' ou 'Lo siento, no puedo'. Use 'Vamos a...' para sugerir.\nErro comum: responder apenas 'sí' ou 'no' sem completar a frase educadamente.",
    "Responder apenas sim/não sem completar a frase educadamente.",
    [ex("¿Te gustaría venir?","Você gostaria de vir?","Convite con te gustaría."),
     ex("Vamos a encontrarnos a las seis.","Vamos nos encontrar às seis.","Sugestión con vamos a."),
     ex("Lo siento, no puedo.","Desculpe, eu não posso.","Recusa educada.")],
    [MC("practice","Escolha o convite.","___ te gustaría venir?","¿Te gustaría",["¿Te gustaría","¿Quieres","¿Puedes","¿Vas"],"Convite con te gustaría.","¿Te gustaría venir?"),
     FB("practice","Complete a sugestión.","___ a las seis.","Vamos a encontrarnos",["Vamos a encontrarnos","Vamos","Encontrémonos","Nos vemos"],"Sugestión con vamos a.","Vamos a encontrarnos a las seis."),
     MC("practice","Escolha a recusa educada.","___ , no puedo.","Lo siento",["Lo siento","Sí","No","Por favor"],"Recusa con lo siento.","Lo siento, no puedo."),
     RE("application","Ordene as palabras.","Forme o convite.","¿Te gustaría venir?",["¿Te","gustaría","venir","?"],"","Comece con ¿Te gustaría.","¿Te gustaría venir?"),
     TR("application","Traduza para o inglês.","Você quer sair hoje à noite?","¿Quieres salir esta noche?","","Convite con quieres.","Sair hoje à noite.",["¿Quieres salir esta noche?"]),
     LI("application","Ouça e escreva a frase.","Listen and type.","Lo siento, no puedo.","Lo siento, no puedo.","","Comece con Lo siento.","Recusa educada."),
     FB("review","Complete a resposta aceitante.","___ , me encantaría.","Sí",["Sí","sí"],"Aceitação con sí.","Sí, me encantaría.",["Sí","sí"])])

# 16. Mini repaso: Viajes y Planes
save(16, W("Mini repaso: Viajes y Planes",
    "Objetivo: integrar dirección, hotel, salud y convites numa situación de viagem completa.\nRegra: combine pedidos de dirección, check-in, partes do cuerpo e convites em uma narrativa curta de viagem.\nErro comum: não conectar as situações da viagem em uma sequência lógica.",
    "Não conectar as situações da viagem em uma sequência lógica.",
    [ex("¿Dónde está el hotel?","Onde fica o hotel?","Dirección de viagem."),
     ex("Tengo una reserva.","Eu tenho uma reserva.","Check-in no hotel."),
     ex("¿Te gustaría venir?","Você gostaria de vir?","Convite de viagem.")],
    [MC("practice","Escolha la dirección del hotel.","___ el hotel.","¿Dónde está",["¿Dónde está","¿Qué","¿Cuándo","¿Quién"],"Localización con ¿Dónde está.","¿Dónde está el hotel?"),
     FB("practice","Complete a reserva.","Tengo una ___.","reserva",["reserva","una reserva","reservas","la reserva"],"Bloco de reserva.","Tengo una reserva."),
     MC("practice","Escolha el convite.","___ te gustaría acompañarnos?","¿Te gustaría",["¿Te gustaría","¿Quieres","¿Puedes","¿Vas"],"Convite con te gustaría.","¿Te gustaría acompañarnos?"),
     RE("application","Ordene as palabras.","Forme a frase de viaje.","Fuimos a la playa",["Fuimos","a","la","playa"],"","Comece con Fuimos.","Fuimos a la playa."),
     TR("application","Traduza para o inglês.","Onde fica o quarto?","¿Dónde está la habitación?","","Pergunta de localización.","Onde fica.",["¿Dónde está la habitación?"]),
     LI("application","Ouça e escreva a frase.","Listen and type.","Vamos a encontrarnos a las seis.","Vamos a encontrarnos a las seis.","","Comece con Vamos a.","Sugestión de encontro."),
     FB("review","Complete a recusa.","___ , no puedo.","Lo siento","","Recusa con lo siento.","Lo siento, no puedo.",["Lo siento","lo siento"])])

print("done ES 6-16")
