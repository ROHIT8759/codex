from collections import UserDict
from decimal import Decimal, localcontext
from random import Random

import pytest

from openai_codex import _nytro_price
from openai_codex.costs import CostTracker, ModelRates, _Turn


def tracker(data):
    t = CostTracker()
    t._turns["t", "u"] = _Turn(None, 0, "m", end=1, usage=[(None, row) for row in data])
    return t


def rates(a=2):
    return {"m": ModelRates(input=Decimal(a), cached_input=Decimal(1), output=Decimal(4))}


def compare(t, mapping):
    with localcontext() as ctx:
        ctx.clear_flags()
        expected = t.estimate("t", "u", rates=UserDict(mapping))
        flags = ctx.flags.copy()
        ctx.clear_flags()
        actual = t.estimate("t", "u", rates=mapping)
        assert ctx.flags == flags
    assert actual == expected
    for key, value in actual.by_model_usd.items():
        assert value.as_tuple() == expected.by_model_usd[key].as_tuple()


@pytest.mark.parametrize("size", [0, 1, 127, 128, 129, 4096])
def test_batch_exact(size):
    rng = Random(89)
    data = [(1, 1, 1)] + [tuple(rng.randrange(10000001) for _ in range(3)) for _ in range(size)]
    t = tracker(data[:size])
    for a in (0, 2, 999, 1000, 1001, "0.25", "-0", "2.00"):
        compare(t, rates(a))
    with localcontext() as ctx:
        ctx.prec = 4
        compare(t, rates())


def test_unsupported_and_mixed():
    for row in [
        (0, 0, 0),
        (1, 0, 2),
        (10_000_001, 1, 1),
        (-1, 1, 1),
        (10_000_000,) * 3,
    ]:
        t = tracker([row] * 128)
        compare(t, rates())
        t._turns["t", "u"].usage[-1] = ("other", (1, 0, 2))
        compare(t, rates())
        compare(t, {})


@pytest.mark.parametrize("answer", [None, 896, -1, 3 * 10**16 + 1, "896"])
def test_optional_result_dispatch_and_fallback(monkeypatch, answer):
    calls = []

    def kernel(rows, prices):
        calls.append((len(rows), prices))
        return answer

    monkeypatch.setattr(_nytro_price, "price_if_enabled", kernel)
    t = tracker([(1, 1, 1)] * 128)
    monkeypatch.delenv("CODEX_NYTRO_PRICE", raising=False)
    compare(t, rates())
    assert not calls
    monkeypatch.setenv("CODEX_NYTRO_PRICE", "1")
    calls.clear()
    compare(t, rates())
    assert calls == [(128, (2, 1, 4))]
    monkeypatch.setenv("CODEX_NYTRO_PRICE", "0")
    calls.clear()
    compare(t, rates())
    assert not calls


def test_missing_native_artifact(monkeypatch):
    def missing():
        raise FileNotFoundError

    monkeypatch.setattr(_nytro_price, "_load_kernel", missing)
    monkeypatch.setenv("CODEX_NYTRO_PRICE", "1")
    compare(tracker([(1, 1, 1)] * 128), rates())


@pytest.mark.parametrize("damage", ["missing", "invalid", "wrong_ir", "corrupt"])
def test_untrusted_artifacts_do_not_load(monkeypatch, tmp_path, damage):
    import json

    folder = tmp_path / "_nytro"
    folder.mkdir()
    manifest = folder / "manifest.json"
    if damage == "invalid":
        manifest.write_text("{", encoding="utf-8")
    elif damage in ("wrong_ir", "corrupt"):
        digest = "c5b2d03f79be2d3a5d6796f673b8f3c0fd2238f8b91cdc59f99049c754be3065"
        manifest.write_text(
            json.dumps(
                {
                    "price.pyvir": digest if damage == "corrupt" else "",
                    "price.abi3.so": "0" * 64,
                }
            ),
            encoding="utf-8",
        )
        (folder / "price.abi3.so").write_bytes(b"damaged")
    monkeypatch.setattr(_nytro_price, "__file__", str(tmp_path / "_nytro_price.py"))
    monkeypatch.setattr(_nytro_price.sys, "platform", "linux")
    monkeypatch.setattr(_nytro_price.platform, "machine", lambda: "x86_64")
    monkeypatch.setenv("CODEX_NYTRO_PRICE", "1")
    _nytro_price._load_kernel.cache_clear()
    try:
        assert _nytro_price.price_if_enabled([("t", "m", (1, 1, 1))], (2, 1, 4)) is None
    finally:
        _nytro_price._load_kernel.cache_clear()
