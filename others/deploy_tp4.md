# Publicação da API do TP4

Use o Render Free para a demonstração HTTP da API. Para a atividade adversarial do TP4, alinhe com o professor o uso de um ambiente de laboratório isolado. A política do Render permite avaliações do próprio serviço, exige consentimento explícito para avaliações da infraestrutura de outro usuário e proíbe DoS e testes diretos da infraestrutura compartilhada sem autorização.

[Política de testes do Render](https://render.com/docs/penetration-testing)

## Criar o serviço

1. No Render, crie um **Web Service** com runtime **Python** e plano **Free**. Conecte o repositório `anderson_breno_francisco`, selecione a branch que contém estas alterações e deixe o diretório raiz em branco.
2. Use `pip install -r requirements.txt` como **Build Command**.
3. Use `uvicorn main:app --app-dir fastapi --host 0.0.0.0 --port $PORT` como **Start Command**.
4. Configure `/health` como **Health Check Path**.
5. Configure as variáveis abaixo antes do primeiro deploy.

| Variável | Valor |
| --- | --- |
| `PYTHON_VERSION` | `3.12.12` |
| `DATABASE_PATH` | `/tmp/support-agent/database.db` |
| `SEED_DEMO_DATA` | `1` |
| `JWT_SECRET_KEY` | Chave aleatória exclusiva do deploy |
| `DEMO_ALICE_PASSWORD` | Senha aleatória para Alice |
| `DEMO_BOB_PASSWORD` | Senha aleatória para Bob |
| `DEMO_ADMIN_PASSWORD` | Senha aleatória para o usuário de exemplo chamado admin |

Na inicialização, a API cria o diretório e o esquema SQLite. Com a carga de demonstração habilitada, um banco sem usuários recebe as três contas e cinco previsões. Em um banco novo, as previsões 1 e 2 são da Alice, 3 e 4 são do Bob e 5 é do usuário chamado admin. Esse usuário tem as mesmas permissões que os demais na API atual.

O Render Free adormece após 15 minutos de inatividade e pode levar cerca de um minuto para responder. Se o disco for recriado, o conjunto inicial volta automaticamente e as gravações da sessão anterior se perdem.

[Guia FastAPI no Render](https://render.com/docs/deploy-fastapi) · [Limites do Render Free](https://render.com/docs/free)

## Validar e compartilhar

1. Abra `/health` e confirme HTTP 200. Confira que o Swagger abre em `/docs`.
2. Faça login com uma conta de demonstração pelo Swagger e confirme que `GET /predictions` retorna as previsões esperadas para ela.
3. Compartilhe com a outra equipe a URL HTTPS, o caminho `/docs`, as contas de demonstração por canal privado e a informação sobre o reinício do banco. Mantenha a chave JWT no Render.

A API publicada já serve o classificador treinado em `POST /classify` e `POST /predict`. O artefato `fastapi/ml/artifacts/intent_classifier.joblib` faz parte do repositório, então o build do Render não precisa treinar nada. Use a mesma faixa de versão do `scikit-learn` do `requirements.txt`. O agente (`agente/`) não é publicado: ele roda na máquina de quem o executa e aponta para a URL da API pela variável `API_URL`.
