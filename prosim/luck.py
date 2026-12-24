import random
import secrets


def new_seed() -> int:
    return secrets.randbelow(2**31 - 1) + 1


def luck_for(seed: int, *event: str | int) -> random.Random:
    return random.Random("/".join(str(part) for part in (seed, *event)))
