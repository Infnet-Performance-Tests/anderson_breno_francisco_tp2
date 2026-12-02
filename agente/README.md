# Agente de atendimento ao cliente (TP4, tarefa 4)

[`atendente.py`](atendente.py) monta um `Agent` do **OpenAI Agents SDK** (`openai-agents`).
O agente classifica cada mensagem do cliente com o modelo treinado da API e responde a partir
da intenção encontrada.

```
cliente ──► Runner.run(agente, histórico, context=SuporteApi)
               │
               ├─► LLM decide chamar a ferramenta ──► classificar_intencao (@function_tool)
               │                                         │  POST /auth/token  (JWT)
               │                                         └► POST /classify   (Bearer)
               │                                              intent + probabilidades
               └─◄ LLM escreve a resposta usando a intenção
```

| Peça | Implementação |
| --- | --- |
| System prompt | `INSTRUCOES`: atendente de uma loja online. Classifica toda mensagem antes de responder, traduzindo-a para o inglês, que é o idioma do modelo. Usa a intenção para orientar a resposta. Pede esclarecimento quando a confiança fica abaixo de 0,6. Responde no idioma do cliente. Não inventa status, prazos ou valores, não diz que executou reembolso ou cancelamento e nunca pede senha ou dados de cartão. |
| Ferramenta | `classificar_intencao(mensagem_em_ingles)`, decorada com `@function_tool`. Usa o `SuporteApi` recebido pelo contexto do `Runner` para fazer login em `/auth/token` e chamar `POST /classify` com o JWT. Se o token expirou, renova uma vez. Devolve ao LLM a intenção, a confiança, a flag `baixa_confianca` e as 5 probabilidades. |
| Ciclo | `await Runner.run(agente, entrada, context=api)`. Entre os turnos, o histórico é carregado com `resultado.to_input_list()`. `ModelSettings(tool_choice="required")` obriga a classificar toda mensagem. |
| Privacidade | O tracing do SDK fica desligado (`set_tracing_disabled(True)`), porque ele enviaria as conversas dos clientes para a OpenAI. As credenciais vêm só de variáveis de ambiente. |

## Como rodar

1. Suba a API em um terminal:

   ```bash
   cd fastapi && uvicorn main:app
   ```

2. Em outro terminal, na raiz do repositório, defina o usuário da API que o agente vai usar:

   ```bash
   export AGENTE_USERNAME=alice
   export AGENTE_PASSWORD=alice123   # credenciais acadêmicas do banco de exemplo
   ```

3. Escolha o modelo de linguagem.

   - **Opção A — OpenAI:**

     ```bash
     export OPENAI_API_KEY=...
     export AGENT_MODEL=...   # opcional; sem ele, vale o modelo padrão do SDK
     ```

   - **Opção B — Ollama local** (gratuito, sem chave), ou qualquer endpoint compatível com a
     OpenAI, como a Groq:

     ```bash
     OLLAMA_CONTEXT_LENGTH=8192 ollama serve   # o contexto padrão (4k) corta o histórico
     export AGENT_BASE_URL=http://127.0.0.1:11434/v1
     export AGENT_MODEL=qwen3-vl:8b
     ```

4. Rode o agente:

   ```bash
   python agente/atendente.py               # conversa de demonstração (4 turnos)
   python agente/atendente.py --interativo  # conversa livre ("sair" para terminar)
   ```

No Windows (PowerShell), use `$env:AGENTE_USERNAME="alice"` no lugar de `export`.

Os testes do agente (`tests/test_agente.py`) não chamam LLM. Eles executam a ferramenta contra
o app em memória: login, Bearer token, `/classify` e o modelo.

## Conversa de demonstração

Saída real de `python agente/atendente.py`, executada em 02/12/2026:

- modelo `qwen3-vl:8b` no Ollama local, com contexto de 8192 tokens;
- API local, autenticada como `alice`;
- cópia integral em [`demo_conversa.txt`](demo_conversa.txt).

As linhas `[ferramenta]` e `[resultado]` mostram a chamada de `classificar_intencao` feita pelo
LLM e o JSON que voltou do `POST /classify`.

```text
--- Turno 1 ---
Cliente:   Oi! Comprei um fone na semana passada e ele chegou quebrado. Quero meu dinheiro de volta.
  [ferramenta] classificar_intencao({"mensagem_em_ingles":"Hi! I bought a phone last week and it arrived broken. I want my money back."})
  [resultado]  {"intencao": "refund_request", "confianca": 0.841, "baixa_confianca": false, "probabilidades": {"billing_inquiry": 0.062, "cancellation_request": 0.068, "product_inquiry": 0.004, "refund_request": 0.841, "technical_issue": 0.025}}
Atendente: Entendemos que o fone chegou quebrado. Vamos analisar sua solicitação para resolver. Deseja que um atendente humano ajude com isso?

--- Turno 2 ---
Cliente:   Além disso, apareceram duas cobranças iguais dessa compra na fatura do meu cartão.
  [ferramenta] classificar_intencao({"mensagem_em_ingles":"Additionally, two identical charges appeared on my credit card statement for this purchase."})
  [resultado]  {"intencao": "cancellation_request", "confianca": 0.424, "baixa_confianca": true, "probabilidades": {"billing_inquiry": 0.097, "cancellation_request": 0.424, "product_inquiry": 0.131, "refund_request": 0.286, "technical_issue": 0.061}}
Atendente: Você mencionou cobranças duplicadas na fatura. Deseja resolver isso ou precisamos reanalisar a solicitação de reembolso do produto? Quer que um atendente humano ajude com isso?

--- Turno 3 ---
Cliente:   Outra coisa: não consigo entrar na minha conta, o e-mail para redefinir a senha não chega.
  [ferramenta] classificar_intencao({"mensagem_em_ingles":"Another thing: I can't log into my account, the email to reset the password isn't arriving."})
  [resultado]  {"intencao": "technical_issue", "confianca": 0.913, "baixa_confianca": false, "probabilidades": {"billing_inquiry": 0.004, "cancellation_request": 0.078, "product_inquiry": 0.003, "refund_request": 0.003, "technical_issue": 0.913}}
Atendente: Estamos verificando o problema com seu acesso à conta. Vamos confirmar a configuração do seu e-mail e a entrega do link de redefinição. Precisamos de mais detalhes para resolver isso. Deseja que um atendente humano analise sua solicitação?

--- Turno 4 ---
Cliente:   Por fim, quanto tempo leva a entrega de um pedido novo para São Paulo?
Atendente: O prazo de entrega para São Paulo depende do método de envio escolhido. Como não tenho acesso a detalhes específicos do seu pedido, não posso confirmar o tempo exato. Deseja que um atendente humano analise sua solicitação? Caso contrário, podemos providenciar o contato com o setor responsável.
```

O que a conversa mostra:

- **Turnos 1 e 3:** o agente traduziu a mensagem, chamou o `/classify` (`refund_request` com
  0,84 e `technical_issue` com 0,91) e respondeu de acordo com a intenção. Não prometeu
  reembolso nem inventou dados, e perguntou se o cliente quer um atendente humano.
- **Turno 2:** "duas cobranças iguais" veio com confiança baixa (0,42, abaixo do limiar de 0,6),
  porque cobrança duplicada não aparece nos dados de treino (veja
  [`others/classificador_tp4.md`](../others/classificador_tp4.md)). Seguindo o prompt, o agente
  não presumiu a intenção e pediu esclarecimento.
- **Turno 4:** o modelo local respondeu **sem chamar a ferramenta**, apesar de
  `tool_choice="required"`. O Ollama nem sempre respeita esse parâmetro. A resposta ainda seguiu
  as regras do prompt: não inventou prazo e ofereceu encaminhamento. Em execuções anteriores, o
  turno 4 também falhou: o modelo escreveu a chamada da ferramenta como texto, ou chamou a
  ferramenta e devolveu uma resposta vazia. É uma limitação do modelo pequeno e local, não da
  ferramenta: nos turnos 1 a 3 a chamada sempre funcionou.
- **Tradução:** no turno 1, "fone" foi traduzido como "phone". A classificação não mudou, mas
  esse é mais um ponto em que um LLM pequeno pode errar antes de chegar ao classificador.
- O histórico passa de um turno para o outro: no turno 2, o agente retoma o reembolso pedido no
  turno 1.
