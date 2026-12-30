def is_id(value):
    """True for plain digits. str.isdigit() alone also accepts characters such as "\u00b2" that int() refuses."""
    return value.isascii() and value.isdigit()
