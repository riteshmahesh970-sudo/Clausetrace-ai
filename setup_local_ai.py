"""One-time opt-in CPU model setup. Does not send documents or questions."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PIP = [sys.executable, "-m", "pip", "--disable-pip-version-check", "install"]


def main():
    subprocess.run(PIP + ["-r", "requirements.txt", "-r", "requirements-ai.txt"], cwd=ROOT, check=True)
    subprocess.run(PIP + ["--index-url", "https://abetlen.github.io/llama-cpp-python/whl/cpu",
                          "--only-binary=:all:", "--no-deps", "llama-cpp-python==0.3.38"],
                   cwd=ROOT, check=True)
    subprocess.run([sys.executable, "model_files.py"], cwd=ROOT, check=True)
    print("Setup complete. Restart ClauseTrace and open Research.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit("Optional setup failed. Review the installation output above. Standard search remains available.")
