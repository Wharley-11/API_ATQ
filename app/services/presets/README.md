# Presets de Google Sheets

`presets.py` contém o dicionário `PRESETS`, com ID da planilha, nome da aba,
modo de escrita e colunas iniciais. A lista é servida por
`POST /api-sheets/presets`; a execução é
`POST /api-sheets/process-preset` (somente admin). Consulte o
[guia de rotas](../../routes/README.md#pdf-e-google-sheets) para o contrato
HTTP e o [guia Sheets](../sheets/README.md) para os formatos de entrada.

## Modos

- **`modo: 1` — planilhas separadas:** `entradas` e `saidas` configuram
  independentemente `start_row`, `name_col`, `value_col` e `date_col`.
- **`modo: 2` — Pida/Calourada:** usa `combined`, uma coluna comum de nomes e
  colunas distintas para valores de entrada e saída.

Cada preset aponta para planilha/aba reais. Antes de alterar a configuração,
confirme acesso da service account e faça uma execução controlada. Não
publique IDs privados ou credenciais de serviço fora do repositório autorizado.

## Relação com a API

`pdf_type=1` processa extrato bancário; `pdf_type=2` processa relatório de
vendas. O backend retorna `{success, message, transactions_count, data}` e
escreve as transações nas colunas do preset. O modo, tipo de PDF e nome do
preset inválidos resultam em erro de validação.

