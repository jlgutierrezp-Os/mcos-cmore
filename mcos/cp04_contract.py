"""Experimental bounded text and exact-factorial contracts; not production API."""
import unicodedata

RAW_UTF8_BYTES_MAX = 4096
NORMALIZED_SCALARS_MAX = 256
FACTORIAL_N_MIN = 0
FACTORIAL_N_MAX = 2000
WHITE_SPACE = frozenset(
    list(range(0x0009, 0x000E))
    + [0x0020, 0x0085, 0x00A0, 0x1680]
    + list(range(0x2000, 0x200B))
    + [0x2028, 0x2029, 0x202F, 0x205F, 0x3000]
)

class ContractError(ValueError):
    """Stable rejection code for machine-readable tests."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def normalize_name(raw):
    """Raw bytes -> strict UTF-8 -> NFC -> White_Space trim -> scalar bound."""
    if type(raw) is not bytes:
        raise ContractError("INVALID_TYPE")
    if len(raw) > RAW_UTF8_BYTES_MAX:
        raise ContractError("RAW_TOO_LONG")
    try:
        decoded = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ContractError("INVALID_UTF8") from exc
    normalized = unicodedata.normalize("NFC", decoded)
    start, end = 0, len(normalized)
    while start < end and ord(normalized[start]) in WHITE_SPACE:
        start += 1
    while end > start and ord(normalized[end - 1]) in WHITE_SPACE:
        end -= 1
    trimmed = normalized[start:end]
    if not trimmed:
        raise ContractError("EMPTY")
    if len(trimmed) > NORMALIZED_SCALARS_MAX:
        raise ContractError("NAME_TOO_LONG")
    return trimmed

def factorial_exact(n):
    """Exact iterative n! for built-in integers in the inclusive range [0, 2000]."""
    if type(n) is not int:
        raise ContractError("INVALID_TYPE")
    if n < FACTORIAL_N_MIN or n > FACTORIAL_N_MAX:
        raise ContractError("OUT_OF_RANGE")
    result = 1
    for factor in range(2, n + 1):
        result *= factor
    return result
