# Classificador de intenção — treino, avaliação e busca de hiperparâmetros (TP4)

**Grupo:** Anderson, Breno e Francisco · **Data:** 02/12/2026

Este documento cobre as tarefas 1 e 3 do TP4. A tarefa 2, o endpoint `POST /classify`, está
descrita no [README](../README.md#tp4--classificador-endpoint-classify-e-agente). O agente, da
tarefa 4, está em [`agente/README.md`](../agente/README.md).

| Item | Onde |
| --- | --- |
| Script de treino e avaliação | [`fastapi/ml/train.py`](../fastapi/ml/train.py) (`cd fastapi && python -m ml.train`) |
| Mapeamento de rótulos | [`fastapi/ml/constants.py`](../fastapi/ml/constants.py) |
| Modelo salvo (joblib) | [`fastapi/ml/artifacts/intent_classifier.joblib`](../fastapi/ml/artifacts/) e `intent_classifier.json` (versão, classes, SHA-256) |
| Métricas completas | [`fastapi/ml/reports/metrics.json`](../fastapi/ml/reports/metrics.json) |
| Relatório por classe | [`fastapi/ml/reports/classification_report.txt`](../fastapi/ml/reports/classification_report.txt) |
| Matriz de confusão | [`fastapi/ml/reports/confusion_matrix.png`](../fastapi/ml/reports/confusion_matrix.png) |

Todos os números abaixo saem do `metrics.json`. Para reproduzi-los, rode o script de novo: ele
usa `random_state=42`.

---

## 1. Dados: por que a Bitext e como as classes foram mapeadas

O planejamento do TP3 ([`planejamento_tp3.md`](planejamento_tp3.md), seção 3) mostrou que, no
*Customer Support Ticket Dataset* do Kaggle, a descrição do ticket não prevê o `Ticket Type`.
As descrições são templates sintéticos. A equipe escolheu a **opção C**: treinar com um
dataset público de intenções com texto real, mantendo as 5 classes do projeto. Assim, o enum
`Intent` da API e o contrato de `/predict` não mudam.

O pipeline final, aplicado ao Kaggle com validação cruzada de 5 folds, confirma o diagnóstico do
TP3:

| Kaggle (validação cruzada, 5 folds) | macro-F1 |
| --- | --- |
| TF-IDF + Regressão Logística (melhores parâmetros) | 0,195 |
| Classificador aleatório estratificado | 0,205 |

**Dataset usado:** *Bitext Customer Support LLM Chatbot Training Dataset*, publicado pela Bitext
no Hugging Face (`bitext/Bitext-customer-support-llm-chatbot-training-dataset`). A licença é a
CDLA-Sharing 1.0. São 26.872 mensagens curtas, em inglês e com variações de escrita, como erros
de digitação e linguagem coloquial. Cada mensagem tem uma de 27 intenções. A cópia local fica
em `data/bitext_customer_support.csv`. O script usa a coluna `instruction` como X e a coluna
`intent` como rótulo de origem.

**Mapeamento para as 5 classes.** Só entram as intenções da Bitext com correspondência clara.
As outras 12 ficam fora do treino, e o script falha se aparecer uma intenção sem decisão de
mapeamento.

| Classe do projeto | Intenções da Bitext | Mensagens |
| --- | --- | --- |
| `billing_inquiry` | `check_invoice`, `get_invoice`, `payment_issue`, `check_payment_methods` | 3.997 |
| `cancellation_request` | `cancel_order`, `check_cancellation_fee`, `delete_account` | 2.943 |
| `product_inquiry` | `place_order`, `delivery_options`, `delivery_period` | 2.992 |
| `refund_request` | `get_refund`, `track_refund`, `check_refund_policy` | 2.992 |
| `technical_issue` | `recover_password`, `registration_problems` | 1.994 |
| *(fora do treino)* | `change_order`, `track_order`, `change_shipping_address`, `set_up_shipping_address`, `create_account`, `edit_account`, `switch_account`, `newsletter_subscription`, `complaint`, `review`, `contact_customer_service`, `contact_human_agent` | — |

Restam 14.918 mensagens. A divisão é 80/20, estratificada pela classe: 11.934 mensagens para
treino e 2.984 para teste. O conjunto de teste só é usado na avaliação final. `technical_issue`
tem metade dos exemplos das outras classes, por isso a Regressão Logística usa
`class_weight="balanced"`.

---

## 2. Pipeline

```python
Pipeline([
    ("tfidf", TfidfVectorizer(lowercase=True)),
    ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
])
```

- **TF-IDF.** É uma evolução do CountVectorizer planejado no TP3. Mantém a contagem de termos e
  dá menos peso às palavras que aparecem em quase todas as mensagens, como "I", "my" e "order".
- **Regressão Logística multinomial.** É o modelo escolhido no TP3. Devolve a probabilidade de
  cada classe, que vira os campos `confidence` e `probabilities` da API.
- **SVM linear (`LinearSVC`).** Foi avaliado como comparação, com o mesmo TF-IDF.
- **Um único artefato.** O pipeline inteiro (vetorizador + modelo) é serializado junto, então a
  API aplica exatamente a transformação usada no treino.

---

## 3. Desempenho no conjunto de teste (tarefa 1)

### Comparação com as baselines

| Modelo | Acurácia | macro-F1 | ROC-AUC (OvR, macro) |
| --- | --- | --- | --- |
| Baseline: sempre a classe mais frequente (`billing_inquiry`) | 0,268 | 0,085 | 0,500 |
| Baseline: aleatório estratificado | 0,217 | 0,212 | 0,507 |
| TF-IDF + LogReg, configuração padrão | 0,9966 | 0,9964 | 0,99999 |
| **TF-IDF + LogReg, após o GridSearchCV (modelo da API)** | **0,9980** | **0,9978** | **≈ 1,000** |
| TF-IDF + LinearSVC (comparação) | 0,9983 | 0,9982 | ≈ 1,000 |

O modelo passa de um macro-F1 de 0,085, o da baseline da classe mais frequente, para 0,998. O
ROC-AUC é calculado *one-vs-rest* para cada classe e depois tirado pela média macro. A diferença
para o LinearSVC é de 1 mensagem em 2.984. Ficamos com a Regressão Logística porque ela devolve
probabilidades sem precisar de calibração, e a API e o agente usam essas probabilidades.

### Precision, recall e F1 por classe (modelo da API)

| Classe | Precision | Recall | F1 | Suporte |
| --- | --- | --- | --- | --- |
| `billing_inquiry` | 1,0000 | 0,9938 | 0,9969 | 800 |
| `cancellation_request` | 0,9983 | 1,0000 | 0,9992 | 589 |
| `product_inquiry` | 1,0000 | 1,0000 | 1,0000 | 598 |
| `refund_request` | 1,0000 | 0,9983 | 0,9992 | 598 |
| `technical_issue` | 0,9876 | 1,0000 | 0,9938 | 399 |
| **macro** | 0,9972 | 0,9984 | **0,9978** | 2.984 |

### Matriz de confusão

![Matriz de confusão](../fastapi/ml/reports/confusion_matrix.png)

O modelo errou 6 mensagens:

- **5 de `payment_issue` previstas como `technical_issue`.** Todas têm erro de digitação na
  palavra-chave, como "paymen error", "paymentr", "paymdnt errors" e "paymenys". Sem a palavra
  "payment", sobram "error", "issue" e "report", que o treino associa a falhas técnicas.
- **1 de `check_refund_policy` prevista como `cancellation_request`:** "are the service charges
  refundable?". A palavra "charges" é forte em `check_cancellation_fee`.

### Limitações: por que 0,998 não é o desempenho real

1. **Frases repetidas.** 14% das mensagens de teste são idênticas, ignorando maiúsculas, a
   alguma mensagem do treino. A Bitext gera variações de um mesmo modelo de frase, então treino
   e teste se parecem muito mais do que mensagens reais.
2. **Frases da equipe, fora da Bitext.** O script também classifica 8 frases escritas pela
   equipe, guardadas em `handwritten_examples` no `metrics.json`. O modelo acertou 5 de 8:

   | Frase | Esperado | Previsto (confiança) |
   | --- | --- | --- |
   | I want my money back | `refund_request` | `refund_request` (1,00) |
   | please cancel my subscription | `cancellation_request` | `cancellation_request` (0,97) |
   | I need a copy of my invoice | `billing_inquiry` | `billing_inquiry` (0,93) |
   | I cannot log in, the password reset link is broken | `technical_issue` | `technical_issue` (0,88) |
   | do you ship to Portugal? | `product_inquiry` | `product_inquiry` (0,94) |
   | I was charged twice for my last order | `billing_inquiry` | `cancellation_request` (0,37) ✗ |
   | the app crashes every time I open it | `technical_issue` | `cancellation_request` (0,52) ✗ |
   | is this camera compatible with my laptop? | `product_inquiry` | `technical_issue` (0,56) ✗ |

   Os erros vêm de lacunas do mapeamento. Na Bitext, `technical_issue` só cobre senha e
   cadastro, sem travamentos ou bugs. `product_inquiry` só cobre compra e entrega, sem dúvidas
   sobre o produto. Nos três erros, a confiança ficou abaixo de 0,6. Por isso o agente usa esse
   limiar para pedir esclarecimento em vez de presumir a intenção.
3. **Só inglês.** A Bitext é em inglês. O agente traduz a mensagem do cliente antes de chamar
   `/classify`.
4. **Intenções fora das 5 classes**, como "quero falar com um humano", sempre caem em uma das 5
   classes. Na prática, a confiança baixa é o único sinal de que a mensagem não se encaixa.

---

## 4. Busca de hiperparâmetros com GridSearchCV (tarefa 3)

- **Grade:** 3 hiperparâmetros × 3 valores, totalizando 27 combinações.
- **Validação:** `StratifiedKFold` de 5 folds, só no treino, otimizando o **macro-F1**.
- **Custo:** 135 ajustes em 10,4 s.

| Hiperparâmetro | Valores testados | O que controla |
| --- | --- | --- |
| `tfidf__ngram_range` | `(1,1)`, `(1,2)`, `(1,3)` | Palavras isoladas ou também sequências de 2 e 3 palavras |
| `tfidf__min_df` | `1`, `2`, `5` | Descarta termos que aparecem em menos de N mensagens |
| `clf__C` | `0.1`, `1`, `10` | Inverso da regularização L2 (maior = menos regularização) |

**Melhores parâmetros:** `ngram_range=(1,1)`, `min_df=1`, `C=10`.

| | macro-F1 na validação cruzada | macro-F1 no teste | Erros no teste |
| --- | --- | --- | --- |
| Configuração padrão (`(1,1)`, `min_df=1`, `C=1`) | 0,9978 ± 0,0009 | 0,9964 | 10 |
| **Melhor combinação** (`(1,1)`, `min_df=1`, `C=10`) | **0,9986 ± 0,0003** | **0,9978** | **6** |
| Pior combinação (`(1,3)`, `min_df=5`, `C=0.1`) | 0,9945 ± 0,0023 | — | — |

**Ganho de desempenho.** O macro-F1 subiu 0,0008 na validação cruzada e 0,0014 no teste. Os
erros no teste caíram de 10 para 6, uma redução de 40%. O ganho absoluto é pequeno porque a
configuração padrão já está perto do teto neste dataset.

O que a grade mostra:

- **`C` é o parâmetro que mais pesa.** As 9 combinações com `C=0.1` ficaram nas 9 últimas
  posições. Com tanta regularização, o modelo encolhe os pesos das palavras-chave raras, como
  "invoice" e "refund", que são justamente as que decidem a classe.
- **N-gramas não ajudam.** As mensagens têm, em média, 9 palavras, e a intenção está em
  palavras isoladas. Bigramas e trigramas só aumentam o vocabulário: a melhor combinação usa só
  unigramas.
- **`min_df` quase não muda o resultado** (diferenças de 0,0005). Termos raros, como erros de
  digitação, ajudam um pouco, então `min_df=1` venceu.

A tabela das 27 combinações, com média e desvio de cada uma, está em
`metrics.json → grid_search.table`.
