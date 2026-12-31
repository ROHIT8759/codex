"""Private, fail-closed loader for the optional verified price kernel."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import platform
import sys
from array import array
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def _load_kernel() -> Callable[..., int] | None:
    """Load only the pinned, package-local artifact. Cache absence and failures."""
    try:
        if (sys.platform, platform.machine(), sys.implementation.name) != (
            "linux",
            "x86_64",
            "cpython",
        ):
            return None
        folder = Path(__file__).resolve().parent / "_nytro"
        if folder.is_symlink():
            return None
        manifest_path = folder / "manifest.json"
        if manifest_path.is_symlink():
            return None
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (
            manifest.get("price.pyvir")
            != "c5b2d03f79be2d3a5d6796f673b8f3c0fd2238f8b91cdc59f99049c754be3065"
        ):
            return None
        for name in ("price.abi3.so", "price.pyvir", "price.pyrcert", "price.smt2"):
            path = folder / name
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != manifest.get(
                name
            ):
                return None
        spec = importlib.util.spec_from_file_location(
            "openai_codex._nytro.price", folder / "price.abi3.so"
        )
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        kernel = getattr(module, "price", None)
        return kernel if callable(kernel) else None
    except Exception:
        return None


def price_if_enabled(
    rows: list[tuple[str, str | None, tuple[int, int, int]]],
    rates: tuple[int, int, int],
) -> int | None:
    """Return the verified integer total, or None when input/artifact is ineligible."""
    if os.environ.get("CODEX_NYTRO_PRICE") != "1":
        return None
    try:
        if type(rows) is not list or not 0 <= len(rows) <= 1_000_000:
            return None
        if type(rates) is not tuple or len(rates) != 3:
            return None
        if any(type(rate) is not int or not 0 <= rate <= 1000 for rate in rates):
            return None
        kernel = _load_kernel()
        if kernel is None:
            return None
        if not rows:
            return 0
        if type(rows[0]) is not tuple or len(rows[0]) != 3:
            return None
        first_model = rows[0][1]
        if type(first_model) is not str or not first_model:
            return None
        x, y, z = array("q"), array("q"), array("q")
        if x.itemsize != 8:
            return None
        for row in rows:
            if type(row) is not tuple or len(row) != 3:
                return None
            _, model, counts = row
            if type(model) is not str or model != first_model:
                return None
            if type(counts) is not tuple or len(counts) != 3:
                return None
            a, b, c = counts
            if type(a) is not int or type(b) is not int or type(c) is not int:
                return None
            if not (0 <= a <= 10_000_000 and 0 <= b <= 10_000_000 and 0 <= c <= 10_000_000):
                return None
            x.append(a)
            y.append(b)
            z.append(c)
        result = kernel(x, y, z, *rates)
        return result if type(result) is int and result >= 0 else None
    except (
        ImportError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        OverflowError,
        AttributeError,
    ):
        return None
