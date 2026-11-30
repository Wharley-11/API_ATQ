# Modelos de dados

Este diretório está reservado para modelos de domínio/ORM, mas atualmente está
vazio. O backend acessa o Supabase por PostgREST e valida objetos de entrada e
saída com [schemas Pydantic](../schemas/README.md).

## Relação com a API

Não há classes de modelo nem endpoints implementados aqui. A persistência
utilizada pelos contratos HTTP e as migrations está documentada no
[README principal](../../README.md#banco-de-dados-e-migrations).

