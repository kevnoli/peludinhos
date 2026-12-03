# Peludinhos API

FastAPI + SQLModel + Alembic, Python 3.13, Postgres 17. O que a API faz e por quê está em [`docs/spec.md`](../docs/spec.md).

## Rodando

```bash
cd api
docker compose -f compose.dev.yaml up -d     # Postgres de dev em 127.0.0.1:5433
uv sync
uv run alembic upgrade head
uv run python -m app.cli generate-secret    # segredo mestre dos CPFs em var/secret/master.key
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
| `uv run python -m app.cli restore <tabela> <id> [--status …]` | restaura um excluído com as mesmas checagens da API (`--status` para adoção/LT) |
| `uv run python -m app.cli replay-erasures [--list arquivo]` | reaplica as exclusões LGPD; rodar depois de qualquer restore, com a lista do snapshot `erasures` mais novo |
| `uv run python -m app.cli reconcile-files` | põe os arquivos de cada foto na pasta certa |

## Configuração (`PELUDINHOS_*`, ou `.env`)

| Variável | Padrão |
| --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://peludinhos:peludinhos@127.0.0.1:5433/peludinhos` |
| `MEDIA_DIR` | `var/media` (fotos em `public/`, servido pelo nginx como `/photos`, e `private/`) |
| `PUBLIC_BASE_URL` | `http://localhost:5173` (usado no `og:image`) |
| `INDEX_HTML` | `var/index.html` (o `index.html` do build, para a rota de preview) |
| `COOKIE_SECURE` | `true` |
| `SECRET_FILE` | `var/secret/master.key` (segredo mestre dos CPFs; fora dos backups, com cópia própria no gerenciador de senhas) |
| `ERASURE_LIST` | `var/secret/erasures.txt` (ids de pessoas apagadas, ao lado do segredo) |
| `ERASURE_UPLOAD_CMD` | vazio; em produção, o comando que copia a lista para o B2 (ex.: `restic backup --tag erasures`; o caminho da lista vai no fim) |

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
app/relations.py  regras de status entre animal, adoções e LTs (spec §5)
app/cpf.py      CPF: dígitos, AES-GCM e índice cego (HMAC), chaves via HKDF
app/erasure.py  exclusão LGPD e lista de exclusões
app/cli.py      create-admin, reset-password, restore, replay-erasures, reconcile-files, generate-secret
```

## O que falta (fases 1 e 2)

- Deploy (Compose de produção, nginx, backups).
- Purge do Cloudflare por prefixo (`/photos/{uuid}`, uma chamada por foto; `pending_purges` guarda o prefixo), ao retirar e ao publicar uma foto: só faz sentido no lançamento.
- Job noturno (reconcile-files já existe no CLI), purge da Lixeira após 30 dias e `restore <tabela> <id>` no CLI.
- Trocar o `mockApi` do frontend pelo HTTP (e renomear Dog → Animal no `web/`).
- Notas de acompanhamento pós-adoção (`adoption_notes`): dependem da pergunta 3 para a administradora.
- Job noturno também apaga `private_files` não usados há mais de 24 h.
