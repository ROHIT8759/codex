"""Build a local experimental extension in a trusted SDK checkout."""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path


def main() -> None:
    if (sys.platform, platform.machine(), sys.implementation.name) != (
        "linux",
        "x86_64",
        "cpython",
    ):
        raise SystemExit("Use Linux x86-64 CPython")
    if version("nytro") != os.environ.get("CODEX_NYTRO_EXPECTED_VERSION", "4.5.0"):
        raise SystemExit("Expected the configured Nytro version")
    source = Path(__file__).resolve().with_name("price.py")
    dest = source.parents[2] / "src/openai_codex/_nytro"
    build(source, dest, "c5b2d03f79be2d3a5d6796f673b8f3c0fd2238f8b91cdc59f99049c754be3065")
    image = source.parents[4] / "codex-rs/skills/src/assets/samples/imagegen/scripts"
    if (image / "remove_chroma_key.py").is_file():
        build(
            source.with_name("fused.py"),
            image / "_nytro",
            "090ea441f001b87ed0d1a724bac48fb3672273cbaed80c920955d082c9db21b3",
        )


def build(source: Path, dest: Path, expected: str) -> None:
    stem = source.stem
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        for command in (["verify"], ["build", "--backend", "c"]):
            subprocess.run(
                ["nytro", command[0], str(source), *command[1:], "--out-dir", tmp],
                check=True,
            )
        subprocess.run(
            [
                "nytro-check",
                str(out / f"{stem}.pyrcert"),
                "--pyvir",
                str(out / f"{stem}.pyvir"),
                "--smt",
                str(out / f"{stem}.smt2"),
                "--require-external",
            ],
            check=True,
        )
        files = [f"{stem}.abi3.so", f"{stem}.pyvir", f"{stem}.pyrcert", f"{stem}.smt2"]
        digests = {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in files}
        if digests[f"{stem}.pyvir"] != expected:
            raise SystemExit(f"Unreviewed IR for {stem}")
        if dest.is_symlink():
            raise SystemExit("Refusing symlinked output directory")
        dest.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest) as staging:
            for name in files:
                staged = Path(staging) / name
                shutil.copyfile(out / name, staged)
                staged.replace(dest / name)
            manifest = Path(staging) / "manifest.json"
            manifest.write_text(json.dumps(digests, indent=2), encoding="utf-8")
            manifest.replace(dest / "manifest.json")


if __name__ == "__main__":
    main()
