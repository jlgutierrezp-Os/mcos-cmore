"""Strict CP-OIPC restricted JSON profile; standard library only."""
from __future__ import annotations
import json
SAFE_INTEGER_MAX = (1 << 53) - 1
class StrictWireError(ValueError):
    pass
def _pairs_no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise StrictWireError("DUPLICATE_JSON_MEMBER:" + key)
        result[key] = value
    return result
def _reject_number(value):
    raise StrictWireError("NON_INTEGER_JSON_NUMBER:" + value)
def _validate(value, path="$"):
    if value is None or type(value) is bool:
        return
    if type(value) is int:
        if not -SAFE_INTEGER_MAX <= value <= SAFE_INTEGER_MAX:
            raise StrictWireError("UNSAFE_JSON_INTEGER:" + path)
        return
    if type(value) is str:
        if any(0xD800 <= ord(ch) <= 0xDFFF for ch in value):
            raise StrictWireError("UNPAIRED_SURROGATE:" + path)
        return
    if type(value) is list:
        for index, item in enumerate(value):
            _validate(item, f"{path}[{index}]")
        return
    if type(value) is dict:
        for key, item in value.items():
            if type(key) is not str or not key.isascii():
                raise StrictWireError("NON_ASCII_MEMBER_NAME:" + path)
            _validate(key, path + ".<key>")
            _validate(item, path + "." + key)
        return
    raise StrictWireError("UNSUPPORTED_JSON_VALUE:" + path)
def canonical_json_bytes(value) -> bytes:
    _validate(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
def strict_json_loads(raw: bytes):
    if type(raw) is not bytes:
        raise StrictWireError("WIRE_INPUT_MUST_BE_BYTES")
    value = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_pairs_no_duplicates, parse_float=_reject_number, parse_constant=_reject_number)
    _validate(value)
    return value
