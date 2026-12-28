"""Local model manifest. Only this script's explicit setup command downloads files."""

import argparse
import hashlib
import os
from pathlib import Path
import tempfile

MINI = "sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/"
TOKENIZER = "tokenizer.json"
ENCODER = "model_quint8_avx2.onnx"
GENERATOR = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
FILES = {
    TOKENIZER: (MINI + TOKENIZER, 466247,
                "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
    ENCODER: (MINI + "onnx/" + ENCODER, 23046789,
              "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"),
    GENERATOR: ("Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/9217f5db79a29953eb74d5343926648285ec7e67/"
                + GENERATOR, 491400032,
                "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"),
}


def directory():
    return Path(os.environ.get("CLAUSETRACE_MODELS") or Path.home() / "ClauseTrace-AI" / "models").expanduser()


def valid(path, name):
    _, size, expected = FILES[name]
    if not path.is_file() or path.stat().st_size != size:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest() == expected


def checked(name):
    path = directory() / name
    if not valid(path, name):
        raise ValueError(f"Missing or damaged {name}. Run model_files.py to install it.")
    return path


def install(name):
    from urllib.request import urlopen

    target = directory() / name
    if valid(target, name):
        return
    url, size, _ = FILES[name]
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        with urlopen("https://huggingface.co/" + url, timeout=90) as response, temporary.open("wb") as out:
            while block := response.read(1024 * 1024):
                if out.tell() + len(block) > size:
                    raise ValueError(f"Unexpected file size for {name}.")
                out.write(block)
        if not valid(temporary, name):
            raise ValueError(f"Download did not match the expected digest for {name}.")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="Verify existing files without downloading")
    cli.add_argument("--semantic-only", action="store_true", help="Omit the generative model")
    args = cli.parse_args()
    for name in FILES:
        if args.semantic_only and name == GENERATOR:
            continue
        try:
            if not args.check:
                install(name)
            print("Verified", checked(name))
        except (OSError, ValueError) as exc:
            cli.error(f"Could not prepare {name}. {exc}")


if __name__ == "__main__":
    main()
