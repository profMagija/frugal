import typing as t
import base64
import pickle
import pickletools
import zlib
import hmac

if t.TYPE_CHECKING:
    from _typeshed import DataclassInstance
else:
    DataclassInstance = object


_ = DataclassInstance

_HMAC_LENGTH = 32


def get_secret_key() -> bytes:
    import os

    key = os.getenv("FRUGAL_SECRET")
    if key is None:
        raise RuntimeError("FRUGAL_SECRET environment variable is not set")

    return key.encode("utf-8")


def s_encode(obj: t.Any) -> str:
    data = pickle.dumps(obj)
    data = pickletools.optimize(data)
    data = zlib.compress(data)
    data = hmac.new(get_secret_key(), data, "sha256").digest() + data
    return base64.b64encode(data).decode("utf-8")


def s_decode(s: str) -> t.Any:
    data = base64.b64decode(s)
    sig = data[:_HMAC_LENGTH]
    data = data[_HMAC_LENGTH:]
    expected_sig = hmac.new(get_secret_key(), data, "sha256").digest()
    if not hmac.compare_digest(sig, expected_sig):
        raise ValueError("Invalid signature")
    data = zlib.decompress(data)
    return pickle.loads(data)
