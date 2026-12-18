# Guia de uso — meu-tutor

Este guia explica como usar cada parte da aplicação no dia a dia. Para instalação e configuração,
veja o [README](../README.md).

## 1. Antes de começar

1. O servidor precisa estar rodando:
   ```powershell
   .\run.ps1
   ```
2. Abra [http://127.0.0.1:8010](http://127.0.0.1:8010) no navegador.
3. Permita o acesso ao microfone quando o navegador pedir.
4. Na primeira execução, o Whisper pode baixar o modelo `small`. Aguarde antes de gravar áudio.

> Dica: use Chrome ou Edge. O recurso de gravação depende de `AudioContext` e `getUserMedia`.

## 2. A tela principal

A interface tem três áreas:

- **Topo:** marca, seletores de idioma, nível e cenário, além do botão **Novo papo**.
- **Abas:** Hoje, Teste de nível, Conversa, Aula, Leitura, Tradução, Flashcards, Revisão e Progresso.
- **Rodapé:** indicador de que tudo roda localmente.

O botão **Novo papo** salva um resumo da conversa atual na memória de longo prazo e começa uma nova
conversa com a mensagem inicial do cenário escolhido.

### Hoje

A aba **Hoje** (tela inicial) mostra a sequência de dias estudados, a meta diária de ações, o XP e um
plano do dia: continuar a aula atual, revisar cards vencidos, revisar erros recentes e sugestões de
leitura, tradução ou conversa. Marque os itens concluídos conforme avança; o app encaminha cada ação
para a aba correspondente.

## 3. Configuração

### Idioma

Escolha entre **Inglês** e **Espanhol**. Cada idioma tem seu próprio nível, cenário, histórico,
flashcards e estatísticas.

### Nível

Os níveis seguem o CEFR:

| Nível | Perfil | O que esperar |
| --- | --- | --- |
| **A1** | Iniciante absoluto | Frases muito curtas, presente, perguntas simples. |
| **A2** | Básico | Frases do dia a dia, passado simples, 2–3 frases por resposta. |
| **B1** | Intermediário | Conversa natural, phrasal verbs, correção de tempos verbais. |
| **B2** | Intermediário superior | Idioma idiomático, debate de ideias, correção de nuances. |
| **C1** | Avançado | Registro sofisticado, coesão, estilo e precisão pragmática. |

O nível muda o vocabulário do tutor, a velocidade do áudio, a severidade das correções e o ponto de
partida da trilha adaptativa.

### Cenário

| Cenário | Foco |
| --- | --- |
| **Cotidiano & Viagens** | Restaurantes, compras, saúde, rotina, cidade, interações sociais. |
| **Carreira & Tech** | Entrevistas, arquitetura de software, IA, trabalho em equipe. |
| **Cultura & Atualidades** | Cinema, música, ciência, livros, sociedade e tecnologia. |

Trocar o cenário atualiza o comportamento do tutor para as próximas mensagens. Para começar do zero
com a abertura típica daquele cenário, use **Novo papo**.

## 3.1 Teste de nível

A aba **Teste de nível** estima seu CEFR atual em **inglês ou espanhol** (conforme o idioma
selecionado no topo):

1. Abra a aba **Teste de nível** e clique em **Começar o teste**.
2. Responda **30 questões objetivas** de gramática, vocabulário, leitura e escuta (do A1 ao C1),
   sorteadas e embaralhadas a partir de um banco validado de 60 questões por idioma. Nas questões de
   escuta, você pode ouvir o áudio até duas vezes.
3. Na última etapa, escreva um texto curto em resposta ao prompt (a meta é 80–120 palavras).
4. Clique em **Enviar teste**. As objetivas são corrigidas de forma determinística no servidor e a
   escrita é avaliada por um juiz de IA local.
5. Veja o CEFR estimado, os subscores por habilidade, pontos fortes/fracos e o histórico de
   tentativas. Aplicar o nível à trilha é opcional.

O teste leva cerca de 12–18 minutos sem consulta; a fala não é avaliada e o resultado é uma
estimativa, não um certificado oficial.

## 4. Aba Conversa

### Enviar texto

1. Escreva no campo inferior, no idioma alvo.
2. Pressione **Enter** ou clique em **Enviar**.
3. O tutor responde no idioma alvo e termina com uma pergunta.

O campo aceita português, mas o ideal é tentar escrever no idioma que você está estudando. O tutor
entende e corrige o que for necessário.

### Gravar voz

1. Clique em **Falar**. O botão fica com o estado de gravação (quadrado pulsando).
2. Fale normalmente, perto do microfone.
3. Clique em **Parar**.
4. O áudio é transcrito pelo Whisper e enviado ao tutor.

Se o microfone for negado, verifique as permissões do site no navegador. Se nada for captado, o app
avisa que não entendeu o áudio.

### Correções

Quando há um erro relevante para o seu nível, aparece um bloco laranja abaixo da resposta:

- **Frase original** riscada;
- **Versão corrigida** em verde;
- **Explicação curta** em português;
- **Tópico gramatical** (ex.: Prepositions, Present Perfect).

O tutor não corrige tudo o tempo todo: ele prioriza erros adequados ao seu nível para não travar a
conversa.

### Áudio das respostas

- Clique em **Ouvir resposta** em qualquer mensagem do tutor.
- O dock de áudio aparece no canto inferior direito com um equalizador.
- Use **1x** para alternar entre velocidade normal e **0.85x**.
- Clique em **Parar** para interromper.

O navegador pode bloquear o autoplay na primeira carga. Se isso acontecer, clique manualmente em
**Ouvir resposta**.

### Memória da conversa

O app guarda o histórico no SQLite. A cada poucas mensagens, o tutor resume o contexto e salva na
memória de longo prazo. Assim ele pode lembrar de preferências e experiências em sessões futuras.

**Novo papo** salva esse resumo e limpa a conversa atual. O cenário e o nível continuam os mesmos.

A memória também guarda fatos estruturados, separados por categoria. Veja e edite tudo na aba
**Progresso**.

## 5. Aba Aula

O **Modo Professor** organiza o estudo em uma trilha A1–C1 com **40 aulas autorais por idioma**
(inglês e espanhol), divididas em duas unidades por nível. Cada unidade combina gramática, chunks de
vocabulário, diálogos, prática aplicada e uma missão de checkpoint, sempre com contextos gerais.

As aulas base são **prontas** (seed local validado): abrir um módulo não espera o modelo local gerar
nada. A IA entra na hora apenas na conversa, na leitura e, nas aulas, para julgar respostas abertas
de tradução que não bateram com as respostas esperadas. Aulas de reforço pessoais continuam sendo
geradas sob demanda.

### Como funciona a trilha

- O módulo atual aparece destacado.
- Módulos concluídos podem ser revisados quando quiser.
- Níveis anteriores ficam disponíveis para revisão.
- Erros recorrentes podem criar aulas de **Reforço** automaticamente.
- Cada aula sugere vídeos externos por nível/tema e uma busca no YouTube.
- Selecione qualquer texto da conversa, leitura ou aula para traduzir, ouvir ou salvar como card.

### Fazer uma aula

1. Abra a aba **Aula**.
2. Clique em **Começar** ou **Continuar** no módulo atual.
3. Leia o quadro: explicação em português, 3 exemplos progressivos, armadilha comum e primeiro exercício.
4. Responda às **7 atividades** por texto ou clique em **Falar**; você pode revelar a resposta antes de avançar.
5. O tutor avalia, corrige e propõe o próximo passo.
6. A aula é concluída quando todas as atividades foram respondidas.

O XP do módulo é proporcional ao acerto (até **80 XP**) e a conclusão adiciona **20 XP**, até
**100 XP por módulo**. O servidor calcula o XP e a precisão, não o modelo.

### Progresso e revisão

- A barra de passos mostra quantos exercícios você já acertou.
- **Refazer aula** limpa o histórico da aula, mas **não remove o XP já conquistado**. O conteúdo é o
  mesmo (aula pronta), sem gerar nada novo.
- O XP total aparece no topo da aba Aula e na aba Progresso.

### Áudio da aula

- O primeiro exercício toca automaticamente quando o navegador permite.
- Use **Ouvir** nos exemplos e nas respostas do professor.
- O botão **Falar** grava sua resposta e envia para a mesma avaliação do texto.

## 6. Aba Leitura

### Gerar um texto

1. (Opcional) Digite um tema, por exemplo: `viagem a Madrid`, `entrevista tech`, `cinema`.
2. Clique em **Gerar texto**.
3. O texto é gerado no seu nível atual.

Se deixar o tema vazio, o modelo escolhe entre viagens, tecnologia, cultura e ciência.

### Ouvir o texto

Clique em **Ouvir texto** no topo do texto gerado. O áudio usa a voz Piper do idioma selecionado e a
velocidade do nível.

### Vocabulário-chave

Cada texto vem com 3 expressões importantes:

- **Ouvir:** pronúncia da expressão isolada.
- **+ Card:** salva a expressão nos flashcards, com tradução e título do texto.
- **Salvar todos:** salva todas as expressões de uma vez.

Expressões repetidas não são duplicadas no mesmo idioma.

### Pergunta de compreensão

1. Leia a pergunta (ou clique em **Ouvir pergunta**).
2. Escreva sua resposta no idioma alvo.
3. Clique em **Responder**.
4. O tutor confirma se você entendeu, dá um feedback curto e pode corrigir a gramática.

O feedback também tem áudio e, se houver erro, um bloco de correção.

## 6.1 Aba Tradução

A aba **Tradução** treina tradução guiada entre o idioma alvo e o português:

1. Escolha a direção: **idioma alvo → português** ou **português → idioma alvo**.
2. (Opcional) Digite um tema e clique em **Gerar texto**.
3. Digite sua tradução no campo de resposta e clique em **Corrigir**.
4. O juiz de IA avalia o significado, mostra a versão natural, uma explicação em português e o
   tópico gramatical relevante. Você pode tentar novamente ou gerar outro texto.

## 7. Aba Flashcards

Os flashcards podem ser criados a partir do vocabulário das leituras, de trechos selecionados na
conversa/aula com a tradução por seleção ou manualmente na própria aba. Cada card guarda:

- termo no idioma alvo;
- tradução em português;
- nível;
- texto de origem;
- contador de domínio.

### Virar o card

Clique no card para alternar entre frente (termo) e verso (tradução e contexto).

### Ouvir

Clique em **Ouvir** para gerar a pronúncia do termo.

### Editar e criar cards

- **Editar** (em cada card): ajusta termo, tradução, contexto e nível. Se o termo ou a tradução
  mudarem, o agendamento de revisão é reiniciado (o card volta para revisão imediata).
- **Novo card**: cria um card manualmente, sem precisar selecionar um texto primeiro.
- A tradução editada passa a ter prioridade nas próximas traduções por seleção daquele termo.

### Avaliar o domínio

| Botão | Efeito |
| --- | --- |
| **Errei** | Zera o contador de domínio. O card volta para o topo da fila. |
| **Difícil** | Reduz o domínio em 1 (mínimo 0). |
| **Dominei** | Aumenta o domínio em 1. |

Os cards são ordenados do menor domínio para o maior, então os mais difíceis aparecem primeiro.

### Excluir

Use o ícone de lixeira no canto do card. A exclusão é permanente.

## 8. Aba Revisão

A revisão lista os erros registrados no idioma atual:

- tópico gramatical;
- frase original (riscada);
- versão corrigida;
- explicação;
- número de vezes que já foi revisado.

Ações:

- **Ouvir:** pronúncia da versão corrigida.
- **Marcar revisado:** incrementa o contador de revisões e atualiza a lista.

Os itens com menos revisões aparecem primeiro. Erros são registrados automaticamente nas abas
Conversa e Leitura quando o tutor detecta um problema.

## 9. Aba Progresso

Mostra, para inglês e espanhol:

- nível atual;
- XP total;
- módulos concluídos e módulo atual;
- total de erros registrados;
- total de revisões feitas;
- os tópicos que mais aparecem nos erros, com uma barra proporcional.

Use essa aba para decidir o que estudar em seguida. Muitos erros em `Prepositions`, por exemplo,
indicam que vale revisar preposições antes de avançar.

### Memória do tutor

A parte inferior da aba mostra o que o tutor lembra sobre você naquele idioma:

- **Resumo narrativo:** contexto geral das conversas anteriores.
- **Fatos estruturados:** preferências, objetivos, eventos, tópicos e informações duráveis.

Ações:

- **Atualizar:** força uma nova extração de memória a partir do histórico recente.
- **Limpar:** apaga toda a memória daquele idioma.
- **Lixeira:** remove um fato específico.

A memória é separada por idioma e também alimenta as aulas e as conversas seguintes.

## 10. Rotina de estudo sugerida (20 minutos)

1. **5 min — Aula:** avance um passo da trilha e leia o quadro com calma.
2. **3 min — Conversa:** responda à pergunta de abertura e tente usar uma estrutura nova.
3. **5 min — Leitura:** gere um texto sobre um tema do seu interesse e leia em voz alta.
4. **4 min — Vocabulário:** salve 3–5 expressões e ouça cada uma.
5. **3 min — Revisão e Progresso:** revise os erros, veja o XP e confira a memória do tutor.

## 11. Dados e privacidade

- Tudo fica em `study_logs.db`, na raiz do projeto.
- Para fazer backup, copie esse arquivo com o servidor parado.
- Para zerar todo o progresso, pare o servidor e apague `study_logs.db`. O app recria o banco no
  próximo início.
- Nenhum texto ou áudio é enviado para serviços externos. O Ollama, o Whisper e o Piper rodam
  localmente.

## 12. Atalhos e detalhes

- **Enter** no campo de conversa envia a mensagem.
- **Enter** no campo de resposta da leitura envia a resposta.
- O dock de áudio pode ser fechado com **Parar**.
- A velocidade do áudio é lembrada enquanto a página estiver aberta.
- O idioma selecionado recarrega a sessão daquele idioma, com histórico próprio.

## 13. Solução de problemas

### O servidor sobe, mas a conversa não responde

- Confirme que o Ollama está rodando: `ollama list`.
- Confirme que o modelo existe: deve aparecer `meu-tutor` na lista.
- Se não existir, rode `ollama create meu-tutor -f Modelfile`.

### Erro de voz ou áudio mudo

- Confirme que os arquivos estão em `voices/` com os nomes exatos:
  `en_US-lessac-medium.onnx` e `es_ES-davefx-medium.onnx` (mais os `.json`).
- Se faltarem, baixe com:
  ```powershell
  .\venv\Scripts\python.exe -m piper.download_voices en_US-lessac-medium es_ES-davefx-medium --download-dir voices
  ```

### Microfone não funciona

- Verifique a permissão do microfone no ícone ao lado da barra de endereço.
- Feche outros apps que estejam usando o microfone.
- Teste em Chrome ou Edge.

### O áudio não toca sozinho

Navegadores bloqueiam autoplay antes de uma interação do usuário. Clique em **Ouvir resposta** ou
**Ouvir texto** manualmente.

### A primeira resposta demora muito

- O Whisper baixa o modelo `small` na primeira execução.
- O modelo local precisa ser carregado na memória na primeira chamada.
- Em CPU, a geração é mais lenta. Uma GPU NVIDIA com CUDA 12 acelera bastante.

### A aba Aula não abre o quadro

- As aulas base são prontas e não dependem do Ollama para abrir; se uma aula de **reforço** pessoal
  não gerar, confirme que o Ollama está rodando e que o modelo `meu-tutor` existe, e tente de novo.
- O XP e o histórico da aula ficam salvos; reiniciar não apaga o que você já conquistou.

### GPU não está sendo usada

- Confirme que os pacotes `nvidia-*` de `requirements-cuda.txt` estão instalados.
- Verifique se o driver NVIDIA e o CUDA 12 estão disponíveis.
- O motor cai automaticamente para CPU se não encontrar CUDA.

### Porta 8010 ocupada

Rode em outra porta:

```powershell
$env:PORT=8011; .\run.ps1
```

E abra `http://127.0.0.1:8011`.

### Esqueci minha senha / quero recomeçar

Não há login. Apague `study_logs.db` com o servidor parado.

## 14. Limitações atuais

- Apenas inglês e espanhol.
- Os flashcards podem ser criados a partir de leituras, da conversa e das aulas, usando a tradução
  por seleção, e podem ser editados ou criados manualmente na aba Flashcards.
- O áudio é gerado por vozes locais do Piper; a qualidade varia por idioma.
- A memória combina um resumo curto e fatos estruturados; não é um histórico completo.
- A trilha tem 40 aulas autorais por idioma, além de reforços criados automaticamente.
- O app é single-user e roda localmente, sem autenticação.

## 15. Onde pedir ajuda

- Consulte o [README](../README.md) para instalação e arquitetura.
- Verifique os logs do terminal do Uvicorn para mensagens de erro.
- Se o problema for no modelo, teste o Ollama diretamente:
  ```powershell
  ollama run meu-tutor
  ```
