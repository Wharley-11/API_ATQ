Para iniciar: uvicorn app.main:app --reload
P/ testes login/cadastro: http://127.0.0.1:8000/docs

Banco de Dados: 
Módulo 1: Site
|- Usuários -> id; nome; email; senha_hash; role;
|- Fórum -> id; titulo; conteúdo; autor_id; data criação;

Módulo 2: E-commerce
|- Produtos: id; nome; preco; estoque; descrição;
|- Pedidos: id; usuario_id; total; status pagamento; data;
|- Carrinho: id; preco_total;

Módulo 3: Automação
|- Automacoes_config: id; usuario_id; tipo ('sheets_para_docs'); google_sheet_id; status;
|- Historico_execucao: id; automacao_id; status; linhas_processadas; mensagem_erro; executado_em

atq_api/
│
├── app/
│   ├── main.py              # ponto de entrada da API
│   ├── routes/              # endpoints organizados por tema
│   │   ├── sheets.py
│   │   ├── auth.py          # Cadastro e Login de usuário
│   │   ├── ecomm.py         # Rotas de produtos e compras
│   │   ├── forum.py         # Rotas de posts dos admins
│   │   ├── forms.py
│   │   └── docs.py
│   ├── services/            # lógica de integração com Google APIs; Funcionalidades
│   │   ├── google_sheets.py
│   │   ├── google_forms.py
│   │   └── google_docs.py
│   ├── models/              # estruturas de dados (schemas)
│   ├── utils/               # funções auxiliares (autenticação, logs, etc.)
│   └── config.py            # variáveis de ambiente e credenciais
│
├── tests/                   # testes unitários e de integração
├── requirements.txt          # dependências do projeto
├── .env                      # variáveis sensíveis (tokens, chaves)
└── README.md                 # documentação do projeto


exemplo de fluxo:
Comando: Limpeza de dados de uma planilha ou mais

Sistema: 
Site avisa a API (POST/sheets/clean)
API acessa o banco de dados, pega as credenciais do Google e o ID da planilha que foi comandado
API conecta na Google Sheets API, puxa os dados, trata, limpa e devolve pro Google.
API registra uma linha na tabela 'historico_execucao' como "Planilha X limpa com sucesso às 14:00"
Site responde "Sucesso!"

