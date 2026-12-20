from os import urandom
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.services.auth import AuthProblem


class BusinessCipher:
    def __init__(self, key):
        if key is None:
            raise AuthProblem(503, "unavailable")
        self.cipher = AESGCM(bytes.fromhex(key.get_secret_value()))

    def seal(self, value: str, field: str):
        nonce = urandom(12)
        return b"\x01" + nonce + self.cipher.encrypt(nonce, value.encode(), field.encode())

    def open(self, value: bytes, field: str):
        if len(value) < 29 or value[:1] != b"\x01":
            raise AuthProblem(503, "unavailable")
        try:
            return self.cipher.decrypt(value[1:13], value[13:], field.encode()).decode()
        except (InvalidTag, UnicodeError):
            raise AuthProblem(503, "unavailable") from None
