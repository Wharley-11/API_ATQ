---
name: supabase-database-security
description: Use when designing, reviewing, testing, or changing PostgreSQL schemas, SQL, migrations, RLS policies, Supabase Storage, Realtime, or Edge Functions. Requires security review and tests before implementation.
---

# Supabase Database and Security Skill

## Objetivo

Projetar, revisar e implementar mudanças de banco de dados e Supabase de forma segura, reproduzível, testável e compatível com o projeto existente.

Aplicar esta skill antes de:
- criar ou alterar tabelas, colunas, índices, funções, triggers ou políticas;
- modificar grants ou configurações de Auth, Storage ou Realtime;
- criar ou mudar Edge Functions;
- investigar vulnerabilidades ou corrigir exposição de dados.

## Regras obrigatórias

1. **Inspecione antes de propor mudanças.** Leia migrations, schema, políticas, tipos gerados, funções e testes existentes. Não invente tabelas, colunas, papéis, secrets ou fluxos que não estejam confirmados.
2. **Escreva o plano de testes antes da implementação.** Registre cenários positivos, negativos, permissões e riscos de regressão. Quando possível, escreva ou atualize os testes antes do código.
3. **Não altere o banco remoto, faça deploy ou aplique migrations sem autorização explícita.** Apresente o impacto e aguarde aprovação para ações que escrevem no ambiente remoto.
4. **Não execute `supabase db reset --linked` em produção.** É destrutivo. `supabase db reset` deve ser usado apenas no ambiente local esperado.
5. **Não exponha segredos.** Nunca peça nem inclua no código valores de chaves, senhas, tokens ou credenciais. Peça apenas o nome da variável quando precisar entender a configuração.
6. **Não reduza segurança para fazer um teste passar.** Corrija o teste ou a implementação sem remover RLS, grants ou autenticação necessária.
7. Se faltar contexto essencial, declare a incerteza e pergunte antes de implementar.

## Fluxo de trabalho

### 1. Reconhecimento e baseline

Antes de editar:

- identifique a estrutura do projeto, a versão do Supabase CLI e a convenção de migrations;
- leia as migrations relevantes e determine se o projeto usa migrations imperativas ou schemas declarativos;
- confirme tabelas, colunas, constraints, índices, funções, triggers, grants e políticas;
- identifique quais clientes e papéis usam o recurso: `anon`, `authenticated`, backend/Edge Function ou `service_role`;
- execute os testes existentes em ambiente local, se disponível, e registre falhas preexistentes;
- procure consultas que possam depender de `SELECT *`, grants amplos, nomes de funções ou formatos de resposta existentes.

Não use uma migration gerada por diff sem revisá-la. O diff é um rascunho e pode omitir mudanças de dados ou produzir alterações inesperadas.

### 2. Planejamento de testes

Antes da implementação, defina quais testes precisam existir e quais comandos os executarão. Priorize testes automatizados no ambiente local.

### 3. Implementação

- Faça uma mudança lógica por migration.
- Use SQL claro, nomes consistentes em `snake_case` e referências qualificadas por schema, como `public.orders`.
- Preserve compatibilidade ou documente claramente qualquer alteração incompatível.
- Evite editar migrations já aplicadas; crie uma nova migration.
- Não modifique dados de produção como parte de uma migration sem justificar o impacto e obter autorização.

### 4. Verificação e entrega

Após implementar:

- aplique a migration no ambiente local;
- execute testes, lint e verificações de tipos pertinentes;
- revise novamente RLS, grants, índices e comportamento concorrente;
- apresente arquivos alterados, testes executados, resultados, limitações e riscos restantes;
- não faça commit, deploy ou alteração remota sem pedido explícito.

## Padrões de PostgreSQL

- Prefira constraints declarativas (`NOT NULL`, `CHECK`, `UNIQUE`, foreign keys) para invariantes que o banco pode garantir.
- Use índices para colunas consultadas frequentemente, inclusive colunas usadas em políticas RLS. Não adicione índices sem um caso de consulta ou justificativa.
- Use parâmetros vinculados em consultas da aplicação. Não concatene valores de usuário em SQL dinâmico.
- Em SQL dinâmico dentro de PL/pgSQL, use `format()` com `%I` para identificadores e parâmetros `USING` para valores.
- Analise concorrência em operações que reservam estoque, alteram saldos, consomem limites ou processam pagamentos. Use transações e bloqueios coerentes, e valide o comportamento em chamadas concorrentes.
- Projete webhooks e tarefas assíncronas para retries: idempotência, estados explícitos, tratamento de duplicatas e recuperação de falhas após efeitos externos.
- Considere o custo e o bloqueio de índices e alterações de tabela em tabelas grandes.
- Não use `SECURITY DEFINER` como solução padrão. Se indispensável:
  - use `SET search_path = ''`;
  - qualifique todos os objetos por schema;
  - limite `EXECUTE` aos papéis necessários;
  - evite expor a função em schemas acessíveis pela API sem necessidade;
  - teste acesso não autorizado e comportamento sob RLS.

## Segurança: revisão obrigatória

### Grants e RLS

Trate **privilégios SQL e RLS como controles distintos**:

- conceda apenas os privilégios de tabela ou coluna necessários;
- habilite RLS em tabelas expostas à API que contenham dados privados;
- crie políticas com escopo explícito de comando e papel (`TO authenticated`, por exemplo);
- use `USING` para restringir linhas existentes e `WITH CHECK` para restringir linhas novas ou atualizadas;
- cubra também `INSERT`, `UPDATE` e `DELETE` — não presuma que uma política de leitura protege escritas;
- teste com usuário anônimo, usuário autenticado proprietário, outro usuário autenticado e acesso privilegiado do backend;
- verifique grants de tabela, grants por coluna e privilégios herdados de outros papéis;
- não confie em RLS como barreira para `service_role`, que pode ignorá-la.

### Identidade, autorização e dados

- Derive a identidade do usuário de uma sessão/JWT verificada; não confie em `user_id`, tenant, papel, preço ou estado enviados pelo cliente.
- Confirme autorização no servidor para operações privilegiadas, mesmo que o frontend esconda botões ou rotas.
- Minimize dados retornados pela API. Evite `SELECT *` em tabelas com campos internos, financeiros, de pagamento ou pessoais.
- Nunca exponha chaves secretas ou credenciais privilegiadas no navegador, app mobile, repositório, logs ou respostas HTTP.
- Não registre tokens, senhas, dados pessoais desnecessários ou payloads sensíveis.
- Use respostas de erro que não revelem detalhes internos, SQL, stack traces ou segredos.

### SQL injection, abuso e concorrência

- Use consultas parametrizadas e valide tipos, comprimentos, formatos e intervalos.
- Em funções privilegiadas, valide entradas, identidade, estado do recurso e limites no banco/servidor.
- Considere abuso de endpoints, enumeração de IDs, replay de webhooks, corrida entre chamadas, duplicação de pagamentos e retries após timeout.
- Use idempotência em operações que possam ser repetidas.
- Não considere CORS um mecanismo de autenticação ou autorização.
- Para webhooks, valide a assinatura ou o mecanismo de autenticação documentado pelo provedor; não confie somente em URL secreta ou payload recebido.

## Diretrizes específicas do Supabase

### Migrations e CLI

- Mantenha alterações de schema em `supabase/migrations/` e no controle de versão.
- Prefira desenvolver e testar localmente antes de aplicar mudanças em um projeto remoto.
- Use `supabase db reset` somente para recriar o banco local de acordo com migrations e seeds.
- Revise migrations geradas por `supabase db diff`; não as aceite cegamente.
- Antes de um `db push`, revise as migrations pendentes e use `supabase db push --dry-run` quando aplicável.
- Nunca aplique migration remota, use `--linked` ou faça deploy sem autorização explícita.
- Regere tipos de banco após mudanças de schema, se o projeto usa tipos gerados.
- Seeds devem conter apenas dados sintéticos de desenvolvimento, sem dados de produção, PII ou secrets.

Referências:
- [Local development workflow](https://supabase.com/docs/guides/local-development/cli-workflows)
- [Database migrations](https://supabase.com/docs/guides/local-development/database-migrations)

### Row Level Security

- Habilite RLS em tabelas acessíveis pela API que contenham dados de usuário ou tenant.
- Prefira políticas de menor privilégio, baseadas em `auth.uid()` ou em relações de associação verificadas no banco.
- Não use políticas amplas como `USING (true)` para dados privados.
- Evite políticas permissivas que concedam acesso acidentalmente por composição com outras políticas.
- Indexe colunas usadas com frequência em expressões RLS.
- Teste isolamento entre usuários e tenants, incluindo tentativas de leitura e escrita cruzadas.

Referência:
- [Row Level Security](https://supabase.com/docs/guides/database/postgres/row-level-security)

### Supabase Auth e chaves

- Use chaves publicáveis apenas em clientes, com RLS e grants apropriados.
- Mantenha chaves secretas e credenciais privilegiadas exclusivamente em servidores ou Edge Functions.
- Prefira variáveis de ambiente e o mecanismo de secrets do Supabase; nunca as codifique em migrations ou código-fonte.
- Não trate uma API key como JWT nem a envie no cabeçalho `Authorization: Bearer` quando a plataforma espera `apikey`.
- Se uma função desabilitar `verify_jwt`, ela deve autenticar e autorizar explicitamente cada chamada.

### Edge Functions

- Use TypeScript/Deno e prefira `Deno.serve` e APIs Web nativas.
- Fixe versões de dependências externas e use prefixos `npm:` ou `jsr:` quando aplicável.
- Valide método HTTP, tamanho e formato do corpo, autenticação, autorização e parâmetros.
- Para chamadas com identidade de usuário, preserve o contexto do usuário e deixe o RLS aplicar as políticas. Use credenciais administrativas apenas quando realmente necessário.
- Leia secrets de variáveis de ambiente; valide a presença das variáveis necessárias e nunca registre seus valores.
- Trate timeouts, erros do provedor, respostas não JSON, retries e limites de recursos.
- Configure CORS restritivamente quando o endpoint for chamado por navegador; CORS não substitui autenticação.
- Teste o comportamento com e sem JWT e com papéis distintos, conforme o modo de autenticação da função.

Referências:
- [Authorization headers](https://supabase.com/docs/guides/functions/auth-headers)
- [Testing and linting](https://supabase.com/docs/guides/local-development/cli/testing-and-linting)

### Storage

- Bucket público significa que objetos podem ser obtidos por URL pública; não o use para arquivos privados.
- Em buckets privados, escreva políticas por operação e limite acesso por usuário, bucket e convenção estável de caminho.
- Não crie políticas amplas que permitam listar objetos privados.
- Teste leitura, upload, atualização, remoção e geração de URLs assinadas com usuários diferentes.

### Realtime

- Escolha Broadcast, Presence ou Postgres Changes conforme o caso e a escala; não exponha canais privados como públicos.
- Para canais privados, configure autorização e políticas em `realtime.messages`.
- Limite tópicos e payloads ao recurso e aos usuários autorizados.
- Teste assinatura, envio, isolamento entre usuários e limpeza das subscriptions no cliente.

## Testes obrigatórios antes de concluir uma implementação

Para cada mudança, selecione os itens aplicáveis e registre explicitamente os que não se aplicam.

### Banco e migration

- [ ] A migration é aplicada em um banco local criado do zero.
- [ ] A migration é reaplicável quando isso for requisito; `IF NOT EXISTS` não deve mascarar uma definição incorreta.
- [ ] Constraints, defaults, índices, foreign keys e tipos correspondem ao comportamento esperado.
- [ ] Rollback ou estratégia de recuperação foi considerada; operações destrutivas estão claramente identificadas.
- [ ] Consultas críticas têm plano e índices apropriados para volume esperado.

### RLS e grants

- [ ] Acesso anônimo permitido é testado; acesso anônimo não permitido é testado negativamente.
- [ ] Usuário autenticado acessa os próprios dados.
- [ ] Outro usuário não lê nem altera os dados do primeiro.
- [ ] Operações de `INSERT`, `SELECT`, `UPDATE` e `DELETE` são testadas separadamente conforme aplicável.
- [ ] Grants SQL por tabela e coluna correspondem ao acesso pretendido.
- [ ] Papéis privilegiados e funções `SECURITY DEFINER` foram revisados.
- [ ] Campos restritos não podem ser consultados pela Data API.

### Funções, transações e concorrência

- [ ] Entradas inválidas, IDs inexistentes, estados inesperados e dados duplicados são testados.
- [ ] Chamadas repetidas são idempotentes quando necessário.
- [ ] Corridas concorrentes foram testadas para estoque, pagamentos, limites e operações financeiras.
- [ ] Erros e rollback não deixam estado parcial.
- [ ] Retry após timeout ou falha externa não duplica efeitos colaterais.

### Edge Functions e integrações

- [ ] Requisição sem credencial, com credencial inválida e com usuário sem autorização é testada.
- [ ] Payload malformado, método inválido e corpo excessivo são testados.
- [ ] Falhas, timeout e respostas inesperadas do provedor são tratados.
- [ ] Secrets ausentes causam falha segura; valores secretos não aparecem em logs ou respostas.
- [ ] Webhooks rejeitam assinaturas inválidas e tratam replay/duplicação.

### Comandos locais recomendados

Execute apenas no ambiente local configurado para o projeto:

```bash
supabase start
supabase db reset
supabase test db
supabase db lint
```

Use `supabase test db` com testes `pgTAP` em `supabase/tests/`. Não execute comandos que atinjam um projeto remoto sem aprovação explícita.

Referências:
- [Testing overview](https://supabase.com/docs/guides/local-development/testing/overview)
- [pgTAP](https://supabase.com/docs/guides/database/extensions/pgtap)
- [CLI testing and linting](https://supabase.com/docs/guides/local-development/cli/testing-and-linting)

## Formato da revisão final

Ao concluir uma tarefa, informe:

1. O que foi alterado e por quê.
2. Riscos de segurança considerados e controles adotados.
3. Testes executados e resultados; diferencie testes não executados.
4. Compatibilidade, rollout e impacto em dados/permissões.
5. Ações remotas ou deploys pendentes de aprovação.

Não declare a mudança “segura” ou “testada” se os testes correspondentes não foram executados.