"""Check the content and signing key of a ClauseTrace JSON export."""

import argparse
import base64
from collections import Counter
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


def _verified(data, fingerprint=None):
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
    return digest(public), item["report"]


def verify(data, fingerprint=None):
    """Preserve the v3 API and format."""
    return _verified(data, fingerprint)[0]


def file_digest(path):
    h = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sources(data, paths, fingerprint=None):
    """Require exactly the set of original files, in any order. Never open paths from a report."""
    key, report = _verified(data, fingerprint)
    sources = report.get("sources")
    if not isinstance(sources, list) or not 2 <= len(sources) <= 8:
        raise ValueError("This report does not contain a supported set of sources.")
    if len(paths) != len(sources):
        raise ValueError("Supply one --source for each original document.")
    expected = []
    for source in sources:
        sha = source.get("sha256") if isinstance(source, dict) else None
        if not isinstance(sha, str) or len(sha) != 64:
            raise ValueError("A source has no original file fingerprint.")
        expected.append(sha)
    if Counter(file_digest(Path(p)) for p in paths) != Counter(expected):
        raise ValueError("The supplied files do not match the signed set of original files.")
    return key


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--fingerprint", help="Trusted SHA-256 fingerprint obtained separately")
    parser.add_argument("--source", type=Path, action="append",
                        help="Repeat for every original file to check the whole set")
    args = parser.parse_args()
    try:
        data = args.file.read_bytes()
        if args.source:
            result = verify_sources(data, args.source, args.fingerprint)
            print("Matched all", len(args.source), "original files.")
        else:
            result = verify(data, args.fingerprint)
    except (ValueError, OSError) as exc:
        parser.exit(1, str(exc) + "\n")
    print("Signature verified. Key fingerprint", result)
    if not args.fingerprint:
        print("Confirm this fingerprint independently before trusting the signer.")
