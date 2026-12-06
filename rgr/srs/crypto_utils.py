"""Вспомогательные функции для реализации протокола Фиата — Шамира."""

import math
import secrets


def is_probable_prime(number: int, rounds: int = 32) -> bool:
    """Тест Миллера — Рабина"""
    if number < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for prime in small_primes:
        if number % prime == 0:
            return number == prime

    d = number - 1
    power = 0
    while d % 2 == 0:
        power += 1
        d //= 2

    for _ in range(rounds):
        base = secrets.randbelow(number - 3) + 2
        value = pow(base, d, number)
        if value in (1, number - 1):
            continue
        for _ in range(power - 1):
            value = pow(value, 2, number)
            if value == number - 1:
                break
        else:
            return False
    return True


def generate_blum_prime(bits: int = 256) -> int:
    """Генерирует простое число p, для которого p mod 4 = 3."""
    if bits < 64:
        raise ValueError("Для демонстрации используйте не менее 64 бит")
    while True:
        candidate = secrets.randbits(bits) | (1 << (bits - 1)) | 3
        if is_probable_prime(candidate):
            return candidate


def generate_keypair(bits: int = 256) -> tuple[int, int, int]:
    """Возвращает (n, secret, public), где public = secret^2 mod n."""
    p = generate_blum_prime(bits)
    q = generate_blum_prime(bits)
    while q == p:
        q = generate_blum_prime(bits)

    modulus = p * q
    while True:
        secret = secrets.randbelow(modulus - 2) + 2
        if math.gcd(secret, modulus) == 1:
            break

    public = pow(secret, 2, modulus)
    return modulus, secret, public
