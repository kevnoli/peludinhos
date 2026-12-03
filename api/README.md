# Peludinhos API

FastAPI + SQLModel + Alembic, Python 3.13, Postgres 17. O que a API faz e por quê está em [`docs/spec.md`](../docs/spec.md).

## Rodando

```bash
cd api
docker compose -f compose.dev.yaml up -d     # Postgres de dev em 127.0.0.1:5433
uv sync
uv run alembic upgrade head
uv run python -m app.cli create-admin --email admin@exemplo.com --name Ana   # pede a senha
PELUDINHOS_COOKIE_SECURE=false uv run uvicorn app.main:app --reload
```

Docs interativas em http://localhost:8000/api/docs. Em HTTP puro (dev) o cookie é `session`; com `PELUDINHOS_COOKIE_SECURE=true` (padrão) vira `__Host-session` e só funciona em HTTPS.

Toda requisição que altera dados precisa do cabeçalho `X-Requested-With` (CSRF).

| Comando | O quê |
| --- | --- |
| `uv run pytest` | testes (usam o banco `peludinhos_test` no mesmo Postgres, recriado a cada execução, montado pelas migrações) |
| `uv run ruff check . && uv run ruff format .` | lint e formatação |
| `uv run ty check` | checagem de tipos |
| `uv run alembic revision --autogenerate -m "…"` | nova migração depois de mudar um modelo; confira com `uv run alembic check` |
| `uv run python -m app.cli reset-password --email …` | troca a senha e encerra as sessões |

## Configuração (`PELUDINHOS_*`, ou `.env`)

| Variável | Padrão |
| --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://peludinhos:peludinhos@127.0.0.1:5433/peludinhos` |
| `MEDIA_DIR` | `var/media` (fotos em `public/`, servido pelo nginx como `/photos`, e `private/`) |
| `PUBLIC_BASE_URL` | `http://localhost:5173` (usado no `og:image`) |
| `INDEX_HTML` | `var/index.html` (o `index.html` do build, para a rota de preview) |
| `COOKIE_SECURE` | `true` |

## Estrutura

```
app/models/     um módulo por entidade: XBase, X (tabela), XCreate, XRead, XUpdate
app/db.py       engine, filtro de soft delete, carimbo de autoria e audit_log
app/auth.py     argon2id, sessões no servidor, rate limit, require_role
app/photos.py   processamento (Pillow) e pastas pública/privada que seguem o estado da foto
app/queries.py  respostas montadas de várias tabelas (lista de animais, timeline, vaquinhas)
app/routers/    um arquivo por prefixo: animals, fundraisers, settings, auth e preview (/animais/{slug} com og:)
app/routers/admin/  idem em /api/admin (animals, timeline, fundraisers, photos, files, settings, trash),
                todos criados com admin_router(), que exige sessão de admin
app/cli.py      create-admin, reset-password
```

## Fase 1: o que falta

- Deploy (Compose de produção, nginx, backups).
- Purge do Cloudflare por prefixo (`/photos/{uuid}`, uma chamada por foto; `pending_purges` guarda o prefixo), ao retirar e ao publicar uma foto: só faz sentido no lançamento.
- Job noturno (reconcile-files já existe no CLI), purge da Lixeira após 30 dias e `restore <tabela> <id>` no CLI.
- Trocar o `mockApi` do frontend pelo HTTP (e renomear Dog → Animal no `web/`).
