"""Check text sources against original Windows or clean Git checkouts."""
from hashlib import sha256


def matches_source(path, expected):
    # Only vary line endings. Some original here-strings had a final CRLF.
    lf = path.read_bytes().replace(b"\r\n", b"\n")
    forms = [lf, lf.replace(b"\n", b"\r\n")]
    if lf.endswith(b"\n"):
        forms.append(lf[:-1] + b"\r\n")
    return any(sha256(data).hexdigest() == expected for data in forms)
