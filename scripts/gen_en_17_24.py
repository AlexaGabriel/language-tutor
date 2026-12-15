#!/usr/bin/env python3
"""Gera app/lessons_content/en/NN.json para as aulas 17-40 (EN)."""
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

# ---------------- 17. Present Perfect vs Past Simple ----------------
save(17, L(17, "Present Perfect vs Past Simple",
    "Objetivo: distinguir presente perfeito (experiência sem tempo marcado) do passado simples (tempo marcado).\nRegra: presente perfeito = have/has + particípio (I have been to London); passado simples = verbo no passado (I went in 2010). Use 'already', 'yet', 'never' com presente perfeito.\nErro comum de brasileiro: usar passado simples com 'already/yet' ou presente perfeito com tempo marcado (2010, ontem).",
    "Usar presente perfeito com tempo marcado (in 2010, yesterday) ou passado simples com already/yet.",
    [EX("I have been to London.","Eu já estive em Londres.","Experiência sem tempo marcado."), EX("I went there in 2010.","Eu fui lá em 2010.","Passado simples com tempo marcado."), EX("Have you ever tried sushi?","Você já experimentou sushi?","Experiência com ever.")],
    [MC("practice","Escolha o presente perfeito.","I ___ to Paris.",["have been","went","go","going"],"have been","Experiência sem tempo marcado.","I have been = já estive."), FB("practice","Complete com have/has.","She ___ seen it.","has","Terceira pessoa usa has.","She has seen."), MC("practice","Escolha o tempo marcado.","I ___ there in 2010.",["went","have gone","go","going"],"went","Tempo marcado pede passado simples.","I went there in 2010."), RE("application","Ordene as palavras.","Forme a experiência.",["ever","tried","you","Have","sushi","?"],"Have you ever tried sushi?","Comece com Have.","Have + you + ever + tried + sushi?"), TR("application","Traduza para o inglês.","Eu já vi esse filme.","I have already seen this movie.","Presente perfeito com already.","Já vi.",["I have already seen this movie."]), LI("application","Ouça e escreva a frase.","Listen and type.","I have never been there.","I have never been there.","Comece com I have never.","Experiência negativa."), FB("review","Complete a negativa.","I ___ never been there.","have","Presente perfeito negativo.","I have never been there.",["have","Have"])], CONS))

# ---------------- 18. Work, Tech & Collaboration Chunks ----------------
save(18, L(18, "Work, Tech & Collaboration Chunks",
    "Objetivo: usar blocos de trabalho, tecnologia e colaboração.\nRegra: blocos prontos: 'attend a meeting', 'send an email', 'work on a project', 'collaborate with', 'deadline'. Não desmonte o bloco.\nErro comum: traduzir cada palavra do bloco separadamente.",
    "Desmontar o bloco pronto palavra por palavra.",
    [EX("attend a meeting","participar de uma reunião","Bloco de trabalho."), EX("send an email","enviar um e-mail","Bloco de comunicação."), EX("collaborate with the team","colaborar com a equipe","Bloco de colaboração.")],
    [MC("practice","Escolha o bloco de reunião.","___ a meeting",["Attend","Go to","Do","Make"],"Attend","Bloco de reunião.","attend a meeting."), FB("practice","Complete o bloco de e-mail.","___ an email","Send","Bloco de comunicação.","send an email."), MC("practice","Escolha o bloco de colaboração.","___ with the team",["Collaborate","Work","Play","Sleep"],"Collaborate","Bloco de colaboração.","collaborate with the team."), RE("application","Ordene as palavras.","Forme o bloco de projeto.",["a","on","project","work"],"work on a project","Comece com work.","work on a project."), TR("application","Traduza para o inglês.","Envie um e-mail agora.","Send an email now.","Bloco de comunicação.","Envie um e-mail.",["Send an email now."]), LI("application","Ouça e escreva a frase.","Listen and type.","I have a deadline tomorrow.","I have a deadline tomorrow.","Comece com I have.","Prazo com deadline."), FB("review","Complete o bloco.","___ a meeting","Attend","Bloco de reunião.","Attend a meeting.",["Attend","attend"])], CONS))

# ---------------- 19. Conditionals & Linking Words ----------------
save(19, L(19, "Conditionals & Linking Words",
    "Objetivo: usar condicionais e palavras de ligação.\nRegra: zero conditional (If + present, present) para fatos; first conditional (If + present, will + base) para futuro provável. Linking: therefore, however, moreover, although.\nErro comum: usar will após if (ex.: 'If I will go') em vez do presente simples.",
    "Usar will após if (If I will go) em vez do presente simples.",
    [EX("If it rains, we stay home.","Se chover, ficamos em casa.","Zero conditional."), EX("If you study, you will pass.","Se você estudar, você passará.","First conditional."), EX("Although it rained, we went out.","Embora chovesse, saímos.","Contraste com although.")],
    [MC("practice","Escolha o zero conditional.","If you heat water, it ___.",["boils","will boil","boiled","boil"],"boils","Fato com presente simples.","it boils = ferve."), FB("practice","Complete o first conditional.","If you study, you ___ pass.","will","Use will para o futuro.","you will pass."), MC("practice","Escolha o linking de contraste.","___ it was late, we stayed.",["Although","Because","So","And"],"Although","Contraste com although.","Although = embora."), RE("application","Ordene as palavras.","Forme o condicional.",["study","you","If","will","pass",","],"If you study, you will pass","Comece com If.","If you study, you will pass."), TR("application","Traduza para o inglês.","Se chover, ficamos em casa.","If it rains, we stay home.","Zero conditional.","Se chover.",["If it rains, we stay home."]), LI("application","Ouça e escreva a frase.","Listen and type.","Although it rained, we went out.","Although it rained, we went out.","Comece com Although.","Contraste com although."), FB("review","Complete o linking.","___ it rained, we stayed.","Although","Contraste com although.","Although it rained.",["Although","although"])], CONS))

# ---------------- 20. Job Interview / Project Update Mission ----------------
save(20, L(20, "Job Interview / Project Update Mission",
    "Objetivo: simular entrevista de emprego e atualização de projeto usando trabalho e condicionais.\nRegra: integre chunks de trabalho (I'm responsible for, I completed) com condicionais (If I get the job...). Responda em frases completas.\nErro comum: responder com palavras soltas em vez de frases completas e profissionais.",
    "Responder com palavras soltas em vez de frases completas e profissionais.",
    [EX("I'm responsible for the project.","Sou responsável pelo projeto.","Responsabilidade no trabalho."), EX("I completed the report.","Eu completei o relatório.","Conclusão de tarefa."), EX("If I get the job, I will start next week.","Se eu conseguir o emprego, começarei na próxima semana.","Condicional futuro.")],
    [MC("practice","Escolha a responsabilidade.","I'm responsible ___ the project.",["for","of","to","with"],"for","Preposição for.","responsible for = responsável por."), FB("practice","Complete a conclusão.","I ___ the report.","completed","Verbo no passado.","I completed = completei."), MC("practice","Escolha o condicional.","___ I get the job,",["If","When","Unless","Because"],"If","Condicional com if.","If I get the job."), RE("application","Ordene as palavras.","Forme o condicional de trabalho.",["job","get","the","I","If","week"],"If I get the job","Comece com If.","If I get the job, I will start."), TR("application","Traduza para o inglês.","Eu completei o relatório.","I completed the report.","Verbo no passado.","Completei.",["I completed the report."]), LI("application","Ouça e escreva a frase.","Listen and type.","I'm responsible for the project.","I'm responsible for the project.","Comece com I'm responsible.","Responsabilidade profissional."), FB("review","Complete o futuro.","I ___ start next week.","will","Futuro com will.","I will start.",["will","Will"])], CONS))

# ---------------- 21. Jobs, Interviews & Soft Skills ----------------
save(21, L(21, "Jobs, Interviews & Soft Skills",
    "Objetivo: falar de empregos, entrevistas e habilidades interpessoais.\nRegra: use 'I am a...' (profissão), 'My strengths are...', 'I work well in a team', 'good communication skills'. Responda perguntas de entrevista com exemplos.\nErro comum: traduzir profissão literalmente ou dizer 'I am doctor' sem artigo.",
    "Dizer 'I am doctor' sem artigo ou traduzir profissão literalmente.",
    [EX("I am a teacher.","Eu sou professora.","Profissão com artigo a."), EX("I work well in a team.","Trabalho bem em equipe.","Habilidade interpessoal."), EX("My strengths are communication and leadership.","Meus pontos fortes são comunicação e liderança.","Pontos fortes.")],
    [MC("practice","Escolha a profissão.","I am a ___.",["teacher","teachers","a teacher","the teacher"],"teacher","Profissão com artigo.","I am a teacher."), FB("practice","Complete a habilidade.","I work well in a ___.",["team"],"team","Bloco de equipe.","work well in a team."), MC("practice","Escolha o ponto forte.","My strengths are ___.",["communication","communicate","communicating","communicates"],"communication","Substantivo após are.","communication = comunicação."), RE("application","Ordene as palavras.","Forme a habilidade de equipe.",["team","work","in","well","a","I"],"I work well in a team","Comece com I.","I work well in a team."), TR("application","Traduza para o inglês.","Eu sou engenheiro.","I am an engineer.","Profissão com an.","Sou engenheiro.",["I am an engineer."]), LI("application","Ouça e escreva a frase.","Listen and type.","My strengths are communication and leadership.","My strengths are communication and leadership.","Comece com My strengths are.","Pontos fortes."), FB("review","Complete a profissão.","I am a ___.","doctor","Profissão com artigo.","I am a doctor.",["doctor","Doctor"])], CONS))

# ---------------- 22. Telling Stories in the Past ----------------
save(22, L(22, "Telling Stories in the Past",
    "Objetivo: contar histórias no passado.\nRegra: use passado simples para ações principais (I went, I saw) e past continuous para ação em andamento (I was walking). Conectores: then, after, when, suddenly.\nErro comum: usar presente para narrar fatos passados ou misturar os tempos sem sentido.",
    "Usar presente para narrar fatos passados ou misturar tempos sem sentido.",
    [EX("I was walking home.","Eu estava voltando para casa.","Past continuous."), EX("Suddenly, I saw a dog.","De repente, vi um cachorro.","Passado simples com suddenly."), EX("Then, I went inside.","Então, entrei.","Sequência com then.")],
    [MC("practice","Escolha o past continuous.","I ___ walking home.",["was","were","am","is"],"was","Primeira pessoa com was.","I was walking."), FB("practice","Complete o passado simples.","Suddenly, I ___ a dog.","saw","Irregular see → saw.","I saw = vi."), MC("practice","Escolha o conector de sequência.","___, I went inside.",["Then","Suddenly","Because","Although"],"Then","Sequência com then.","Then = então."), RE("application","Ordene as palavras.","Forme a história.",["walking","was","I","home"],"I was walking home","Comece com I.","I was walking home."), TR("application","Traduza para o inglês.","Então, entrei.","Then, I went inside.","Sequência com then.","Então.",["Then, I went inside."]), LI("application","Ouça e escreva a frase.","Listen and type.","I was walking home.","I was walking home.","Comece com I was.","Ação em andamento no passado."), FB("review","Complete o conector.","___, I saw a dog.","Suddenly","Conector de surpresa.","Suddenly = de repente.",["Suddenly","suddenly"])], CONS))

# ---------------- 23. Giving Opinions & Agreeing Politely ----------------
save(23, L(23, "Giving Opinions & Agreeing Politely",
    "Objetivo: dar opiniões e concordar/discordar educadamente.\nRegra: use 'I think...', 'In my opinion...', 'I agree', 'I disagree', 'I see your point, but...'. Mantenha tom respeitoso.\nErro comum: discordar de forma direta demais (ex.: 'You are wrong') em vez de 'I disagree' ou 'I see your point, but...'.",
    "Discordar de forma direta demais (You are wrong) em vez de I see your point, but.",
    [EX("I think it's a good idea.","Acho que é uma boa ideia.","Opinião com I think."), EX("I agree with you.","Concordo com você.","Concordância."), EX("I see your point, but...","Eu vejo seu ponto, mas...","Discordância educada.")],
    [MC("practice","Escolha a opinião.","___ it's a good idea.",["I think","I says","I thinking","Think I"],"I think","Opinião com I think.","I think = acho que."), FB("practice","Complete a concordância.","I ___ with you.","agree","Concordância com agree.","I agree with you."), MC("practice","Escolha a discordância educada.","___ your point, but...",["I see","You are","No","Wrong"],"I see","Discordância educada.","I see your point."), RE("application","Ordene as palavras.","Forme a concordância.",["you","with","agree","I"],"I agree with you","Comece com I.","I agree with you."), TR("application","Traduza para o inglês.","Eu vejo seu ponto, mas...","I see your point, but.","Discordância educada.","Vejo seu ponto.",["I see your point, but."]), LI("application","Ouça e escreva a frase.","Listen and type.","I think it's a good idea.","I think it's a good idea.","Comece com I think.","Opinião."), FB("review","Complete a concordância.","I ___ with you.","agree","Concordância com agree.","I agree with you.",["agree","Agree"])], CONS))

# ---------------- 24. Mini Review: Work & Storytelling ----------------
save(24, L(24, "Mini Review: Work & Storytelling",
    "Objetivo: integrar trabalho, entrevistas, condicionais e histórias no passado.\nRegra: combine profissão, responsabilidades, condicionais de carreira e narrativa no passado em uma situação de entrevista/conta de história.\nErro comum: não conectar as experiências de trabalho em uma história coerente.",
    "Não conectar as experiências de trabalho em uma história coerente.",
    [EX("I am a teacher.","Eu sou professora.","Profissão."), EX("I was walking home.","Eu estava voltando para casa.","Passado contínuo."), EX("If I get the job, I will start next week.","Se eu conseguir o emprego, começarei na próxima semana.","Condicional futuro.")],
    [MC("practice","Escolha a profissão.","I am a ___.",["teacher","teachers","a teacher","the teacher"],"teacher","Profissão com artigo.","I am a teacher."), FB("practice","Complete o passado contínuo.","I ___ walking home.","was","Past continuous com was.","I was walking."), MC("practice","Escolha o condicional.","___ I get the job,",["If","When","Unless","Because"],"If","Condicional com if.","If I get the job."), RE("application","Ordene as palavras.","Forme a condição de trabalho.",["job","get","the","I","If","week"],"If I get the job","Comece com If.","If I get the job."), TR("application","Traduza para o inglês.","Eu sou engenheiro.","I am an engineer.","Profissão com an.","Sou engenheiro.",["I am an engineer."]), LI("application","Ouça e escreva a frase.","Listen and type.","I'm responsible for the project.","I'm responsible for the project.","Comece com I'm responsible.","Responsabilidade no trabalho."), FB("review","Complete o futuro.","I ___ start next week.","will","Futuro com will.","I will start.",["will","Will"])], CONS))

print("done 17-24")
