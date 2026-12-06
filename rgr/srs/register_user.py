"""Создание пользователя: открытый ключ записывается серверу, закрытый — клиенту."""

import argparse
import json
from pathlib import Path

from crypto_utils import generate_keypair

ROOT = Path(__file__).resolve().parents[1]
USERS_FILE = ROOT / "data" / "users.json"


def register(username: str, bits: int = 256) -> Path:
    if not username or any(ch.isspace() for ch in username):
        raise ValueError("Логин не должен быть пустым или содержать пробелы")

    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    users = json.loads(USERS_FILE.read_text(encoding="utf-8")) if USERS_FILE.exists() else {}
    if username in users:
        raise ValueError(f"Пользователь {username!r} уже существует")

    modulus, secret, public = generate_keypair(bits)
    users[username] = {"n": str(modulus), "v": str(public)}
    USERS_FILE.write_text(json.dumps(users, indent=2, ensure_ascii=False), encoding="utf-8")

    credentials = ROOT / "data" / f"client_{username}.json"
    credentials.write_text(
        json.dumps({"username": username, "n": str(modulus), "s": str(secret)}, indent=2),
        encoding="utf-8",
    )
    try:
        credentials.chmod(0o600)
    except OSError:
        pass

    print(f"Пользователь {username!r} зарегистрирован.")
    print(f"Открытый ключ сохранён на сервере: {USERS_FILE}")
    print(f"Файл закрытого ключа клиента: {credentials}")
    print("Файл клиента нельзя передавать на сервер.")
    return credentials


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Регистрация пользователя протокола Фиата — Шамира")
    parser.add_argument("username", help="Логин пользователя")
    parser.add_argument("--bits", type=int, default=256, help="Размер каждого простого множителя (по умолчанию 256 бит)")
    args = parser.parse_args()
    register(args.username, args.bits)
