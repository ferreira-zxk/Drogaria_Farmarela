import bcrypt
from django.contrib.auth.hashers import BCryptPasswordHasher


class LegacyBCrypt(BCryptPasswordHasher):
    """PHP bcrypt authenticates the first 72 UTF-8 bytes. Django rehashes on login."""

    def verify(self, password, encoded):
        _, digest = encoded.split("$", 1)
        try:
            return bcrypt.checkpw(password.encode("utf-8")[:72], digest.encode("ascii"))
        except (ValueError, UnicodeError):
            return False
