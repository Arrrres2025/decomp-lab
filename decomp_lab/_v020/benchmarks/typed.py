"""Closed, data-only wire format shared by the host and the isolated evaluator."""
import hashlib
import json
import math

_RESERVED = "$decomp_value"


def _json(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=True, separators=(",", ":"), sort_keys=True)


def encode(value, *, typed=False, canonical=False):
    """Preserve Python container types, including nested dict keys and input insertion order."""
    cls = type(value)
    if cls in (str, int, bool, type(None)) or cls is float and math.isfinite(value):
        return value
    if cls is list:
        return [encode(x, typed=typed, canonical=canonical) for x in value]
    if cls in (tuple, set, frozenset):
        items = [encode(x, typed=typed, canonical=canonical) for x in value]
        if cls is not tuple:
            items.sort(key=_json)
        return {_RESERVED: cls.__name__, "items": items}
    if cls is dict:
        if not typed and _RESERVED not in value and all(type(k) is str for k in value):
            return {k: encode(v, typed=k in ("args", "expected"), canonical=canonical)
                    for k, v in value.items()}
        pairs = [[encode(k, typed=True, canonical=canonical), encode(v, typed=True, canonical=canonical)]
                 for k, v in value.items()]
        if canonical:
            pairs.sort(key=lambda pair: _json(pair[0]))
        return {_RESERVED: "dict", "items": pairs}
    raise ValueError("Unsupported value or non-finite number in typed case")


def decode(data):
    if type(data) is list:
        return [decode(x) for x in data]
    if type(data) is not dict:
        return encode(data)
    if _RESERVED not in data:
        return {k: decode(v) for k, v in data.items()}
    if set(data) != {_RESERVED, "items"} or type(data["items"]) is not list:
        raise ValueError("Invalid typed data")
    tag, items = data[_RESERVED], data["items"]
    if tag == "dict":
        result = {decode(k): decode(v) for k, v in items}
    elif tag in ("tuple", "set", "frozenset"):
        result = {"tuple": tuple, "set": set, "frozenset": frozenset}[tag](map(decode, items))
    else:
        raise ValueError("Unknown type tag")
    if len(result) != len(items):
        raise ValueError("Duplicate key or element")
    return result


def fingerprint(value, *, ordered=False):
    """Domain equality is type-strict. Mapping order matters only for mutation checks."""
    data = encode(value, typed=True, canonical=not ordered)
    return hashlib.sha256(_json(data).encode()).hexdigest()
