"""Admin commands: `python -m app.cli <command> …` (spec §3, §8)."""

import argparse
import getpass
import sys

from sqlmodel import Session, func, select

from app import models  # noqa: F401  (registers tables)
from app.auth import end_sessions, set_password
from app.db import engine
from app.models.user import Role, User


def _ask_password() -> str:
    while True:
        first = getpass.getpass("Senha: ")
        if not 8 <= len(first) <= 200:
            print("Use de 8 a 200 caracteres.")
            continue
        if getpass.getpass("Repita a senha: ") != first:
            print("As senhas não conferem.")
            continue
        return first


def _find_user(session: Session, email: str) -> User | None:
    return session.exec(select(User).where(func.lower(User.email) == email.strip().lower())).first()


def create_admin(args) -> int:
    with Session(engine) as session:
        if _find_user(session, args.email):
            print(f"Já existe um usuário com o e-mail {args.email}.", file=sys.stderr)
            return 1
        password = args.password or _ask_password()
        user = User(email=args.email.strip().lower(), name=args.name.strip(), role=Role.admin)
        session.add(user)
        session.flush()
        set_password(session, user, password)
        session.commit()
        print(f"Admin criado: {user.email}")
    return 0


def invite(_args) -> int:
    from app.config import config
    from app.invites import INVITE_TTL, create_invite

    with Session(engine) as session:
        token, _ = create_invite(session)
        session.commit()
    hours = int(INVITE_TTL.total_seconds() // 3600)
    print(f"{config.public_base_url.rstrip('/')}/convite/{token}")
    print(f"Vale por {hours} horas e para uma conta só. Envie só para quem vai ser admin.", file=sys.stderr)
    return 0


def reset_password(args) -> int:
    with Session(engine) as session:
        user = _find_user(session, args.email)
        if user is None:
            print(f"Nenhum usuário com o e-mail {args.email}.", file=sys.stderr)
            return 1
        set_password(session, user, args.password or _ask_password())
        end_sessions(session, user.id)
        session.commit()
        print(f"Senha trocada e sessões encerradas: {user.email}")
    return 0


def reconcile_files(_args) -> int:
    from app import cloudflare
    from app.photos import ensure_dirs, reconcile

    ensure_dirs()
    with Session(engine) as session:
        moved = reconcile(session)
        session.commit()
    cloudflare.drain()
    print(f"Fotos movidas para a pasta certa: {moved}")
    return 0


RESTORABLE = ("animals", "photos", "timeline", "fundraisers", "expenses", "adoptions", "foster_stays")


def restore(args) -> int:
    """Same checks as the API: parent first, one-active rules, and for
    adoptions and stays the status both ways (spec §5, §8)."""
    import uuid

    from fastapi import HTTPException

    from app import cloudflare
    from app.models.animal import AnimalStatus, StatusChange
    from app.routers.admin import adoptions, animals, expenses, foster_stays, fundraisers, photos, timeline

    row_id = uuid.UUID(args.id)
    change = StatusChange(status=AnimalStatus(args.status) if args.status else None)
    actions = {
        "animals": lambda s: animals.restore_animal(row_id, s),
        "photos": lambda s: photos.restore_photo(row_id, s),
        "timeline": lambda s: timeline.restore_entry(row_id, s),
        "fundraisers": lambda s: fundraisers.restore_fundraiser(row_id, s),
        "expenses": lambda s: expenses.restore_expense(row_id, s),
        "adoptions": lambda s: adoptions.restore_adoption(row_id, s, change),
        "foster_stays": lambda s: foster_stays.restore_stay(row_id, s, change),
    }
    with Session(engine) as session:
        try:
            actions[args.table](session)
        except HTTPException as e:
            print(f"Não restaurado: {e.detail}", file=sys.stderr)
            return 1
    cloudflare.drain()
    print(f"Restaurado: {args.table} {row_id}")
    return 0


def replay_erasures(args) -> int:
    """Run after every restore, with the list from the newest restic snapshot
    tagged `erasures`, before the app is opened (spec §7)."""
    from pathlib import Path

    from app.erasure import listed_ids, replay

    ids = listed_ids(Path(args.list) if args.list else None)
    with Session(engine) as session:
        changed = replay(session, ids)
    print(f"Exclusões na lista: {len(ids)}; reaplicadas agora: {changed}")
    return 0


def generate_secret(_args) -> int:
    import os
    import secrets

    from app.config import config

    path = config.secret_file
    if path.exists():
        print(f"Já existe um segredo em {path}; não foi alterado.", file=sys.stderr)
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(secrets.token_hex(32) + "\n")
    print(f"Segredo criado em {path}. Guarde uma cópia no gerenciador de senhas: sem ele, os CPFs se perdem.")
    return 0


def maintenance(_args) -> int:
    from app.erasure import ErasureError
    from app.maintenance import nightly
    from app.photos import ensure_dirs

    ensure_dirs()
    try:
        erased, purged, moved, removed = nightly()
    except ErasureError as e:
        print(str(e), file=sys.stderr)
        return 1
    print(
        f"Exclusões reaplicadas: {erased}; registros limpos: {purged}; fotos movidas: {moved}; arquivos removidos: {removed}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser(
        "invite", help="gera um link de convite para criar uma conta de admin (24 h, uso único)"
    )
    p.set_defaults(func=invite)

    p = sub.add_parser("create-admin", help="cria a conta de admin direto (pede a senha)")
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--password", help=argparse.SUPPRESS)  # tests/scripts only
    p.set_defaults(func=create_admin)

    p = sub.add_parser("reset-password", help="troca a senha e encerra todas as sessões")
    p.add_argument("--email", required=True)
    p.add_argument("--password", help=argparse.SUPPRESS)
    p.set_defaults(func=reset_password)

    p = sub.add_parser("reconcile-files", help="põe os arquivos de cada foto na pasta que o estado dela pede")
    p.set_defaults(func=reconcile_files)

    p = sub.add_parser("restore", help="restaura um registro excluído (com as mesmas checagens da API)")
    p.add_argument("table", choices=RESTORABLE)
    p.add_argument("id")
    p.add_argument("--status", help="novo status do animal, quando a adoção/LT afeta o status")
    p.set_defaults(func=restore)

    p = sub.add_parser(
        "replay-erasures", help="reaplica a lista de exclusões LGPD (depois de restaurar um backup)"
    )
    p.add_argument("--list", help="arquivo da lista (padrão: PELUDINHOS_ERASURE_LIST)")
    p.set_defaults(func=replay_erasures)

    p = sub.add_parser("generate-secret", help="cria o segredo mestre dos CPFs, se ainda não existir")
    p.set_defaults(func=generate_secret)

    p = sub.add_parser("maintenance", help="executa a manutenção noturna")
    p.set_defaults(func=maintenance)

    args = parser.parse_args(argv)
    if getattr(args, "password", None) is not None and not 8 <= len(args.password) <= 200:
        print("Use de 8 a 200 caracteres.", file=sys.stderr)
        return 1
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
