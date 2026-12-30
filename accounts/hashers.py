from django.contrib.auth.hashers import PBKDF2PasswordHasher


class PinHasher(PBKDF2PasswordHasher):
    """For school-issued 6-digit PINs, so a class list imports in seconds.

    The login limit is what protects a PIN. Django rehashes it at full strength at the first login.
    """

    algorithm = "pbkdf2_pin"
    iterations = 20_000
