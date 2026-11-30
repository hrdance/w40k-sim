"""Build backend/build/lambda.zip: the w40k package plus its dependencies,
compiled for AWS Lambda (Python 3.12, arm64). Works on Windows and Linux.

From backend/:
    uv run python scripts/build_lambda.py

Both Lambda functions (API and refresh) use this same zip, with different
handlers. boto3 isn't bundled: the Lambda Python runtime already has it.
"""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
BUILD = BACKEND / "build"
STAGE = BUILD / "lambda"
ZIP = BUILD / "lambda.zip"

PYTHON_VERSION = "3.12"
PLATFORM = "aarch64-manylinux_2_28"  # Lambda arm64 runs Amazon Linux 2023 (glibc 2.34)


def run(*args: str) -> None:
    print("+", " ".join(args), flush=True)
    subprocess.run(args, check=True, cwd=BACKEND)


def main() -> None:
    shutil.rmtree(STAGE, ignore_errors=True)
    STAGE.mkdir(parents=True)
    requirements = BUILD / "requirements.txt"

    run("uv", "export", "--frozen", "--no-dev", "--no-hashes", "--no-emit-project",
        "--output-file", str(requirements))
    run("uv", "pip", "install", "--target", str(STAGE), "--requirements", str(requirements),
        "--python-platform", PLATFORM, "--python-version", PYTHON_VERSION,
        "--only-binary", ":all:")
    shutil.copytree(BACKEND / "src" / "w40k", STAGE / "w40k",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    ZIP.unlink(missing_ok=True)
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        # Sorted, with fixed timestamps, so unchanged code gives an identical zip.
        for path in sorted(STAGE.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                info = zipfile.ZipInfo(path.relative_to(STAGE).as_posix(), (2020, 1, 1, 0, 0, 0))
                info.external_attr = 0o644 << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(info, path.read_bytes())
    print(f"Built {ZIP} ({ZIP.stat().st_size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    sys.exit(main())
