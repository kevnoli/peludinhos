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
        if len(first) < 10:
            print("Use pelo menos 10 caracteres.")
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
    from app.photos import ensure_dirs, reconcile

    ensure_dirs()
    with Session(engine) as session:
        moved = reconcile(session)
    print(f"Fotos movidas para a pasta certa: {moved}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("create-admin", help="cria a conta de admin (pede a senha)")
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

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
