Para iniciar: uvicorn app.main:app --reload
P/ testes login/cadastro: http://127.0.0.1:8000/docs

/routes/profile.py - definir html

melhorar os loggers:
DEBUG: Para informações detalhadas de diagnóstico. Desligado em produção. (Ideal para o seu exemplo de divergência de índices).

INFO: Para eventos importantes de alto nível (ex: "Usuário X realizou login com sucesso", "Iniciando processamento da planilha Y"). Não exagere na quantidade por requisição.

WARNING / ERROR: Para situações anormais que precisam de atenção (ex: falhas de conexão com banco, dados corrompidos).