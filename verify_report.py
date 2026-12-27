"""Check the content and signing key of a ClauseTrace JSON export."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

FORMAT = "ClauseTrace/evidence-v1"


def canonical(item):
    return json.dumps(
        item, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(b):
    return base64.b64encode(b).decode("ascii")


def sign(key, report):
    return dict(
        format=FORMAT,
        public_key=encode(key.public_key().public_bytes_raw()),
        signature=encode(key.sign(canonical(report))),
        report=report,
    )


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Repeated field")
    return obj


def verify(data, fingerprint=None):
    try:
        item = json.loads(data, object_pairs_hook=unique_keys)
        if (
            set(item) != {"format", "public_key", "signature", "report"}
            or item["format"] != FORMAT
            or item["report"]["format"] != FORMAT
        ):
            raise ValueError()
        public = base64.b64decode(item["public_key"], validate=True)
        key = Ed25519PublicKey.from_public_bytes(public)
        key.verify(base64.b64decode(item["signature"], validate=True), canonical(item["report"]))
        if item["report"]["fingerprint"] != digest(public):
            raise ValueError()
    except (
        ValueError,
        TypeError,
        KeyError,
        InvalidSignature,
        RecursionError,
        OverflowError,
    ) as exc:
        raise ValueError(
            "Cannot verify this file. Check that it is an unmodified signed ClauseTrace JSON report."
        ) from exc
    if fingerprint is not None and digest(public) != fingerprint.strip().lower():
        raise ValueError("The report was signed by a different key.")
    return digest(public)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--fingerprint", help="Trusted SHA-256 fingerprint obtained separately")
    args = parser.parse_args()
    try:
        result = verify(args.file.read_bytes(), args.fingerprint)
    except (ValueError, OSError) as exc:
        parser.exit(1, str(exc) + "\n")
    print("Signature verified. Key fingerprint", result)
    if not args.fingerprint:
        print("Confirm this fingerprint independently before trusting the signer.")
