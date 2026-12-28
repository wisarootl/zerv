"""Wrapper codegen: `zerv describe-args` JSON in, generated wrapper sources out.

Run through `bake codegen`. Each emitter turns the shared model into one language's files.
"""

from __future__ import annotations

from pathlib import Path

from scripts.bakefile.codegen.model import load_model
from scripts.bakefile.codegen.python_emitter import emit_python
from scripts.bakefile.codegen.ts_emitter import emit_ts

PYTHON_MODULE = Path("python/src/zerv/_generated.py")
TS_MODULE = Path("nodejs/src/generated.ts")
GENERATED_FILES = (PYTHON_MODULE, TS_MODULE)


def generate(describe_args_json: str) -> dict[Path, str]:
    model = load_model(describe_args_json)
    return dict(zip(GENERATED_FILES, (emit_python(model), emit_ts(model)), strict=True))
