import hashlib


def seeded(*parts) -> float:
    """Stable 0..1 value for simulated attributes (same input, same answer)."""
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64
