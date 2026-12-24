import random
import secrets

LARGEST_SEED = 2**63 - 1


def new_seed() -> int:
    return secrets.randbelow(LARGEST_SEED) + 1


def luck_for(seed: int, *event: str | int) -> random.Random:
    return random.Random("/".join(str(part) for part in (seed, *event)))
