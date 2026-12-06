"""Клиент протокола Фиата — Шамира."""

import argparse
import json
import math
import secrets
import socket
from pathlib import Path


def receive_json(connection: socket.socket) -> dict:
    buffer = bytearray()
    while True:
        chunk = connection.recv(1)
        if not chunk:
            raise ConnectionError("Сервер закрыл соединение")
        if chunk == b"\n":
            return json.loads(buffer.decode("utf-8"))
        buffer.extend(chunk)
        if len(buffer) > 1_000_000:
            raise ValueError("Слишком большое сообщение")


def send_json(connection: socket.socket, message: dict) -> None:
    connection.sendall((json.dumps(message) + "\n").encode("utf-8"))


def authenticate(host: str, port: int, credentials_file: Path) -> bool:
    credentials = json.loads(credentials_file.read_text(encoding="utf-8"))
    username = credentials["username"]
    modulus = int(credentials["n"])
    secret = int(credentials["s"])

    with socket.create_connection((host, port), timeout=10) as connection:
        connection.settimeout(10)
        send_json(connection, {"type": "login", "username": username})
        params = receive_json(connection)
        if params.get("type") != "params":
            print("Сервер отклонил запрос:", params.get("message", "неизвестная ошибка"))
            return False

        server_modulus = int(params["n"])
        public = int(params["v"])
        rounds = int(params["rounds"])
        if server_modulus != modulus:
            print("Ошибка: параметры клиента не совпадают с параметрами сервера")
            return False

        print(f"Получены открытые параметры. Начало проверки: {rounds} раундов.")
        for round_number in range(1, rounds + 1):
            # r — случайное число из Z*n; x — обязательство клиента.
            while True:
                r = secrets.randbelow(modulus - 2) + 2
                if math.gcd(r, modulus) == 1:
                    break
            x = pow(r, 2, modulus)
            send_json(connection, {"type": "commitment", "x": str(x)})

            challenge_message = receive_json(connection)
            if challenge_message.get("type") == "result":
                print(f"Сервер отклонил доказательство в раунде {challenge_message.get('round', round_number)}")
                print("РЕЗУЛЬТАТ: авторизация отклонена")
                return False
            if challenge_message.get("type") != "challenge":
                print("Некорректный ответ сервера")
                return False
            challenge = int(challenge_message["e"])

            # При e=0 отправляется r, при e=1 — r*s (mod n).
            y = (r * pow(secret, challenge, modulus)) % modulus
            send_json(connection, {"type": "response", "y": str(y)})
            print(f"Раунд {round_number}/{rounds}: ответ отправлен")

        result = receive_json(connection)
        if result.get("type") == "result" and result.get("ok"):
            print("РЕЗУЛЬТАТ: авторизация успешно пройдена")
            return True
        print("РЕЗУЛЬТАТ: сервер отклонил авторизацию")
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Клиент Фиата — Шамира")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--credentials", type=Path, required=True, help="Файл с закрытым ключом клиента")
    args = parser.parse_args()
    try:
        authenticate(args.host, args.port, args.credentials)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print("Ошибка клиента:", error)
