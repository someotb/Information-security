"""Автоматическая демонстрация честной и ошибочной авторизации."""

import json
import socket
import threading
import time
from pathlib import Path

from rgr.srs.client import authenticate
from rgr.srs.register_user import register
from rgr.srs.server import serve

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    username = "demo_user"
    credentials_path = ROOT / "data" / f"client_{username}.json"
    users_path = ROOT / "data" / "users.json"

    # Для повторного запуска удаляем только тестовую учётную запись.
    users = json.loads(users_path.read_text(encoding="utf-8")) if users_path.exists() else {}
    users.pop(username, None)
    users_path.parent.mkdir(parents=True, exist_ok=True)
    users_path.write_text(json.dumps(users, indent=2), encoding="utf-8")
    credentials_path.unlink(missing_ok=True)
    register(username)

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    stop_event = threading.Event()
    server_thread = threading.Thread(target=serve, args=("127.0.0.1", port, stop_event), daemon=True)
    server_thread.start()
    time.sleep(0.2)

    print("\n=== ТЕСТ 1: правильный закрытый ключ ===")
    valid = authenticate("127.0.0.1", port, credentials_path)

    print("\n=== ТЕСТ 2: неправильный закрытый ключ ===")
    wrong_path = ROOT / "data" / "client_wrong.json"
    credentials = json.loads(credentials_path.read_text(encoding="utf-8"))
    credentials["s"] = str((int(credentials["s"]) + 1) % int(credentials["n"]))
    wrong_path.write_text(json.dumps(credentials), encoding="utf-8")
    invalid = authenticate("127.0.0.1", port, wrong_path)
    wrong_path.unlink(missing_ok=True)

    stop_event.set()
    server_thread.join(timeout=1)
    print("\n=== ИТОГ ===")
    print("Правильный ключ:", "УСПЕХ" if valid else "ОШИБКА")
    print("Неправильный ключ:", "ОТКЛОНЁН" if not invalid else "НЕОЖИДАННЫЙ УСПЕХ")


if __name__ == "__main__":
    main()
