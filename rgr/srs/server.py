"""Сервер авторизации по протоколу Фиата — Шамира."""

import argparse
import json
import secrets
import socket
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USERS_FILE = ROOT / "data" / "users.json"
ROUNDS = 20


def receive_json(connection: socket.socket) -> dict:
    """Читает одно JSON-сообщение, заканчивающееся символом новой строки."""
    buffer = bytearray()
    while True:
        chunk = connection.recv(1)
        if not chunk:
            raise ConnectionError("Клиент закрыл соединение")
        if chunk == b"\n":
            return json.loads(buffer.decode("utf-8"))
        buffer.extend(chunk)
        if len(buffer) > 1_000_000:
            raise ValueError("Слишком большое сообщение")


def send_json(connection: socket.socket, message: dict) -> None:
    connection.sendall((json.dumps(message) + "\n").encode("utf-8"))


def load_users() -> dict:
    if not USERS_FILE.exists():
        return {}
    return json.loads(USERS_FILE.read_text(encoding="utf-8"))


def authenticate_connection(connection: socket.socket, address) -> None:
    try:
        hello = receive_json(connection)
        if hello.get("type") != "login":
            send_json(connection, {"type": "error", "message": "Ожидался запрос login"})
            return

        username = hello.get("username", "")
        user = load_users().get(username)
        if user is None:
            send_json(connection, {"type": "error", "message": "Неизвестный пользователь"})
            print(f"[{address}] Отказ: неизвестный пользователь {username!r}")
            return

        modulus = int(user["n"])
        public = int(user["v"])
        send_json(connection, {"type": "params", "n": str(modulus), "v": str(public), "rounds": ROUNDS})

        for round_number in range(1, ROUNDS + 1):
            commitment = receive_json(connection)
            if commitment.get("type") != "commitment":
                raise ValueError("Некорректный формат обязательства")
            x = int(commitment["x"])
            if not 0 <= x < modulus:
                raise ValueError("Обязательство находится вне диапазона")

            challenge = secrets.randbelow(2)
            send_json(connection, {"type": "challenge", "e": challenge})

            response = receive_json(connection)
            if response.get("type") != "response":
                raise ValueError("Некорректный формат ответа")
            y = int(response["y"])
            if not 0 <= y < modulus:
                send_json(connection, {"type": "result", "ok": False, "round": round_number})
                print(f"[{address}] Отклонён {username!r}: неверный диапазон ответа")
                return

            # Проверка: y^2 = x * v^e (mod n).
            expected = (x * pow(public, challenge, modulus)) % modulus
            actual = pow(y, 2, modulus)
            if actual != expected:
                send_json(connection, {"type": "result", "ok": False, "round": round_number})
                print(f"[{address}] Отклонён {username!r}: ошибка в раунде {round_number}")
                return

        send_json(connection, {"type": "result", "ok": True, "rounds": ROUNDS})
        print(f"[{address}] Пользователь {username!r} успешно авторизован ({ROUNDS} раундов)")
    except (ConnectionError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"[{address}] Ошибка протокола: {error}")
        try:
            send_json(connection, {"type": "error", "message": "Ошибка обмена данными"})
        except OSError:
            pass
    finally:
        connection.close()


def serve(host: str = "127.0.0.1", port: int = 5000, stop_event=None) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen()
        server.settimeout(0.5)
        print(f"Сервер запущен: {host}:{port}")
        while stop_event is None or not stop_event.is_set():
            try:
                connection, address = server.accept()
            except socket.timeout:
                continue
            threading.Thread(
                target=authenticate_connection,
                args=(connection, address),
                daemon=True,
            ).start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Сервер Фиата — Шамира")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    serve(args.host, args.port)
