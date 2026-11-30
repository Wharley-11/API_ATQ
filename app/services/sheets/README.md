# PDFs e Google Sheets

O módulo lê relatórios Infinite Pay em PDF, normaliza suas transações e grava
os dados em uma planilha Google via `gspread`. A API HTTP que o expõe está em
[routes/sheets.py](../../routes/sheets.py) e
[app/routes/README.md](../../routes/README.md#pdf-e-google-sheets).

## Componentes

- `pdf_service.py` extrai texto com PyPDF2, agrupa transações e datas por
  página, reconhece tipo, nome e valor e separa entradas de saídas.
- `sheets_service.py` autentica sob demanda com service account, resolve
  planilha/aba, sanitiza valores antes da escrita e grava colunas configuradas.
  Guarda em memória as últimas transações sincronizadas para a rota de leitura.
- A rota `sheets.py` coordena parser e escritor; erros de formato são `400`,
  instabilidade de transporte Google é `503` e erro inesperado é `500`.

## API

| Método e caminho | Entrada | Resultado |
|---|---|---|
| `GET /api-sheets/pdf-types` | Nenhuma | Tipos disponíveis: `1` extrato bancário e `2` relatório de vendas Infinite Pay. |
| `POST /api-sheets/presets` | Nenhuma | Lista nomes de presets. |
| `POST /api-sheets/process-preset` | Query `preset_name`, `pdf_type`; multipart `file` | Extrai e grava conforme mapeamento do preset. Role admin. |
| `POST /api-sheets/process-advanced` | Query `sheet_id`, `worksheet_name`, `pdf_type`; multipart `file`, `column_configs`, `start_row?` | Extrai e grava nas colunas escolhidas. Role admin. |
| `GET /api-sheets/api/transactions` | `limit` (1–500), `offset` | Lê apenas o cache do processo atual. |

`column_configs` é uma lista JSON de objetos com `column` (letras maiúsculas),
`category` (`income` ou `expenses`) e `field` (`transaction_type`, `name`,
`amount` ou `date`). Cada coluna pode aparecer uma única vez. Se o PDF contiver
uma categoria de transação, essa categoria precisa de ao menos uma coluna
configurada.

## Configuração operacional

Configure `GOOGLE_CREDENTIALS_FILE` (padrão `credentials.json`) para um JSON
de service account, habilite Google Sheets/Drive APIs e compartilhe a planilha
com o e-mail dessa conta. Não versione as credenciais. Consulte
[presets](../presets/README.md) para a disposição de colunas inicial.

