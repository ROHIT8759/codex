# Nytro execution in Codex

Build once from the repository root on Linux x86-64 CPython with a C11 compiler and Python headers. Tested under Ubuntu WSL2. Use a separate trusted environment. Nytro 4.5.0 is dual-licensed under Apache-2.0 OR MIT; review its installed license files and select the applicable terms.

~~~bash
set -e
python3 -m venv /var/tmp/codex-nytro
source /var/tmp/codex-nytro/bin/activate
pip install nytro==4.5.0 z3-solver==5.5.0.0 pydantic==2.14.4 packaging==26.4 Pillow==13.0.0
python sdk/python/scripts/nytro/verify_price.py
python sdk/python/scripts/nytro/check_price.py
~~~

The first script builds both price.py and fused.py in a full checkout. It checks the certificates, requires external replay and compares the reviewed IR hashes before placing extensions beside the SDK and image helper. Use sdk/python/src on PYTHONPATH for the source SDK. Keep local _nytro directories out of published packages. Restart Python after rebuilding. The manifest protects local file consistency only. A trusted build and installation are required.

Python batching and Pillow are the defaults. CODEX_NYTRO_PRICE=1 opts into the native pricing kernel; CODEX_NYTRO_IMAGE=1 opts into the native image kernel. Both fall back when the pinned artifact is unavailable. Importing the SDK never invokes a compiler.

Pricing uses the native weighted sum directly after validating the single-model batch. The public API accepts the same Decimal inputs as before. The kernel requires 128–1,000,000 observations, a single plain dictionary entry, exact integer counts up to ten million and nonnegative whole Decimal rates with exponent zero up to 1000. Precision, exponent range and first-quotient guards preserve the original representation. Unsupported cases retain the original row calculation. Python batching can be faster when building typed arrays costs more than arithmetic.

The fused image kernel clears matching pixels and very low alpha in a packed RGBA buffer and returns the transparent count. It applies to pure green hard keys without spill cleanup and at most 100 million pixels. Decoding, optional filters, counting after filters and encoding stay in Pillow. The CLI and server themselves are Rust programs and do not load Python extensions.
