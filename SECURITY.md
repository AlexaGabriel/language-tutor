# Política de segurança

O `meu-tutor` foi projetado para rodar localmente e não deve expor dados de estudo, áudio ou credenciais para serviços de terceiros.

## Versões suportadas

Correções de segurança são aplicadas à branch `main`.

## Como relatar uma vulnerabilidade

Não abra uma issue pública com detalhes exploráveis. Use o recurso **Report a vulnerability** na aba Security do repositório no GitHub, ou entre em contato privado com o mantenedor pelo perfil [AlexaGabriel](https://github.com/AlexaGabriel).

Inclua, se possível:

- descrição do problema e impacto;
- passos para reproduzir;
- versão do Python e do sistema operacional;
- arquivos ou configurações envolvidos, sem anexar segredos, bancos pessoais ou modelos.

## Escopo e boas práticas

- O servidor escuta em `127.0.0.1` por padrão; ao usar Docker ou expor em rede, aplique autenticação e proxy reverso adequados.
- Nunca versione `.env`, `study_logs.db`, `training_data.jsonl`, modelos GGUF ou vozes locais.
- Relate imediatamente qualquer exposição acidental de credenciais para que possam ser revogadas.
