"""Offline CI smoke and parity checks. Run after verify_price.py."""

import os
import random
import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from openai_codex import _nytro_price, costs  # noqa: E402


def main() -> None:
    if not __debug__:
        raise RuntimeError("Run without -O")
    os.environ["CODEX_NYTRO_PRICE"] = "1"
    assert _nytro_price.price_if_enabled([], (0, 0, 0)) == 0
    maximum = [("t", "m", (10_000_000, 10_000_000, 10_000_000))] * 1_000_000
    assert _nytro_price.price_if_enabled(maximum, (1000, 1000, 1000)) == 30_000_000_000_000_000
    assert _nytro_price.price_if_enabled(maximum + maximum[:1], (1, 1, 1)) is None
    del maximum
    rng = random.Random(782)
    for size in (1, 128, 256, 4096):
        for rates in ((2, 1, 4), (1000, 1000, 1000), (0, 0, 0)):
            rows = [("t", "m", (90, 11, 5))]
            for _ in range(size - 1):
                rows.append(("t", "m", tuple(rng.randrange(10_000_001) for _ in range(3))))
            expected = sum(x * rates[0] + y * rates[1] + z * rates[2] for _, _, (x, y, z) in rows)
            assert _nytro_price.price_if_enabled(rows, rates) == expected
    rates = {"m": costs.ModelRates(input=Decimal(2), cached_input=Decimal(1), output=Decimal(4))}
    kernel = _nytro_price._load_kernel()
    assert kernel is not None
    with patch.object(_nytro_price, "_load_kernel", return_value=kernel) as loader:
        assert costs._batch_price([("t", "m", (90, 11, 5))] * 128, rates) == (
            "m",
            Decimal("0.027008"),
        )
        loader.assert_called_once()
    print("12 native differential cases, empty and maximum lengths and SDK dispatch passed")


if __name__ == "__main__":
    main()
