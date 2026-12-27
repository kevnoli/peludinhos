# Peludinhos API

FastAPI + SQLModel + Alembic, Python 3.13, Postgres 17.

## Rodando

```bash
cd api
docker compose -f compose.dev.yaml up -d     # Postgres de dev em 127.0.0.1:5433
uv sync
uv run alembic upgrade head
uv run python -m app.cli generate-secret    # segredo mestre dos CPFs em var/secret/master.key
uv run python -m app.cli invite    # link de convite para criar uma conta de admin (24 h, uso único)
PELUDINHOS_COOKIE_SECURE=false uv run uvicorn app.main:app --reload
```

Docs interativas em http://localhost:8000/api/docs. Em HTTP puro (dev) o cookie é `session`; com `PELUDINHOS_COOKIE_SECURE=true` (padrão) vira `__Host-session` e só funciona em HTTPS.

Toda requisição que altera dados precisa do cabeçalho `X-Requested-With` (CSRF).

## Prestação de contas

- `GET /api/reports` lista os meses com dados em ordem decrescente. `GET /api/reports/{AAAA-MM}` retorna os totais, gastos, resgates e adoções do mês em `America/Bahia`. `GET /api/admin/reports/{AAAA-MM}/pdf` (só admin) devolve o mesmo relatório em PDF (A4), com todos os gastos; as fontes (Fredoka e Nunito, OFL) e o logo ficam em `app/assets/`.
- `GET /api/animals/{slug}/expenses` retorna `{ total_cents, expenses }`. Os pedidos concluídos de `GET /api/fundraisers` também incluem os gastos vinculados.
- `/api/admin/expenses` permite listar e criar gastos. Use `GET`, `PATCH` e `DELETE` em `/api/admin/expenses/{id}` e `POST` em `/api/admin/expenses/{id}/restore`.
- Envie `spent_at` como `AAAA-MM-DD` e `amount_cents` em centavos. Para anexar um recibo, envie a foto a `POST /api/admin/photos` com `owner_kind=receipt` e informe o ID em `receipt_photo_id` no gasto. O recibo fica privado até o admin salvar `receipt_public: true` para aquela foto.
- Para registrar o progresso de uma vaquinha, envie `raised_cents` a `PATCH /api/admin/fundraisers/{id}`. A resposta pública mostra `missing_cents`.
- Uma rifa vai em `raffle` (`number_count`, `price_cents`, `draw_on` opcional como `AAAA-MM-DD`, `prizes` com `name` e `winning_number`) ao criar ou editar um pedido de dinheiro; `raffle: null` a remove. As vendas vão a `PUT /api/admin/fundraisers/{id}/raffle/sales` com `{ "buyers": [{ "name", "whatsapp", "numbers": [...] }], "numbers": [...] }` (`numbers` fora de `buyers` são os vendidos sem nome). Os compradores só aparecem nas rotas de admin; o público vê só `sold_numbers`. O sorteio vem depois de encerrar as vendas (`POST …/raffle/close`; `…/raffle/reopen` desfaz enquanto nenhum prêmio foi sorteado): `PUT …/raffle/prizes/{índice}/winner` com `{ "number": 20 }` (ou `null` para desfazer) marca o ganhador de um prêmio. Um número sorteado precisa estar vendido e não ter ganhado outro prêmio. Com rifa, `raised_cents` é calculado (vendidos × valor) e não aceita valor manual.

## Comandos

| Comando | O quê |
| --- | --- |
| `uv run pytest` | testes (usam o banco `peludinhos_test` no mesmo Postgres, recriado a cada execução, montado pelas migrações) |
| `uv run ruff check . && uv run ruff format .` | lint e formatação |
| `uv run ty check` | checagem de tipos |
| `uv run alembic revision --autogenerate -m "…"` | nova migração depois de mudar um modelo; confira com `uv run alembic check` |
| `uv run python -m app.cli reset-password --email …` | troca a senha e encerra as sessões |
| `uv run python -m app.cli restore <tabela> <id> [--status …]` | restaura um excluído com as mesmas checagens da API (`--status` para adoção/LT) |
| `uv run python -m app.cli replay-erasures [--list arquivo]` | reaplica as exclusões LGPD; rodar depois de qualquer restore, com a lista do snapshot `erasures` mais novo |
| `uv run python -m app.cli reconcile-files` | põe os arquivos de cada foto na pasta certa |
| `uv run python -m app.cli maintenance` | reaplica exclusões, limpa a Lixeira e os anexos órfãos, reconcilia fotos e reenvia purges pendentes |

## Configuração (`PELUDINHOS_*`, ou `.env`)

| Variável | Padrão |
| --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://peludinhos:peludinhos@127.0.0.1:5433/peludinhos` |
| `MEDIA_DIR` | `var/media` (fotos em `public/`, servido pelo nginx como `/photos`, e `private/`) |
| `PUBLIC_BASE_URL` | `http://localhost:5173` (usado no `og:image`) |
| `INDEX_HTML` | `var/index.html` (o `index.html` do build, para a rota de preview) |
| `COOKIE_SECURE` | `true` |
| `API_DOCS` | `true` (`/api/docs` e `/api/openapi.json`; o `compose.yaml` desliga em produção) |
| `SECRET_FILE` | `var/secret/master.key` (segredo mestre dos CPFs; fora dos backups, com cópia própria no gerenciador de senhas) |
| `ERASURE_LIST` | `var/secret/erasures.txt` (ids de pessoas apagadas, ao lado do segredo) |
| `ERASURE_UPLOAD_CMD` | vazio; em produção, o comando que copia a lista para o B2 (ex.: `restic backup --tag erasures`; o caminho da lista vai no fim) |
| `CLOUDFLARE_ZONE_ID`, `CLOUDFLARE_API_TOKEN` | vazios; a fila de purge é ativada quando ambos estão configurados |

## Estrutura

```
app/models/     um módulo por entidade: XBase, X (tabela), XCreate, XRead, XUpdate
app/db.py       engine, filtro de soft delete, carimbo de autoria e audit_log
app/auth.py     argon2id, sessões no servidor, rate limit, require_role
app/photos.py   processamento (Pillow) e pastas pública/privada que seguem o estado da foto
app/public_cache.py  respostas públicas prontas em memória, válidas só enquanto nada muda no banco
app/queries.py  respostas montadas de várias tabelas (animais, timeline, vaquinhas e prestação de contas)
app/routers/    um arquivo por prefixo: animals, fundraisers, reports, settings, auth e preview (/animais/{slug} com og:)
app/routers/admin/  idem em /api/admin (animals, timeline, fundraisers, expenses, reports, photos, files, settings, trash),
                todos criados com admin_router(), que exige sessão de admin
app/relations.py  regras de status entre animal, adoções e LTs (spec §5)
app/cpf.py      CPF: dígitos, AES-GCM e índice cego (HMAC), chaves via HKDF
app/erasure.py  exclusão LGPD e lista de exclusões
app/invites.py  convites de admin (link de uso único, 24 h)
app/cli.py      invite, create-admin, reset-password, restore, replay-erasures, reconcile-files, generate-secret
```

## O que falta

- O [runbook de deploy](../deploy/README.md) cobre o servidor, Cloudflare, backups e ensaio de restauração.
- Integrar a prestação de contas, os gastos e a atualização do progresso das vaquinhas no frontend.
- Notas de acompanhamento pós-adoção (`adoption_notes`): dependem da pergunta 3 para a administradora.
