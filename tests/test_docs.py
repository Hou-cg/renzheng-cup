"""Guard rail: prose must not drift from results/.

`tools/check_numbers.py` regenerates results/NUMBERS.md and traces every 4+
decimal value in README.md and HANDOFF.md back to a value produced by the
pipeline. This test runs the same verification, so a stale number left in the
prose after a rerun fails CI instead of reaching the paper.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from foodweb import config


def _load_checker():
    path = Path(config.ROOT) / "tools" / "check_numbers.py"
    spec = importlib.util.spec_from_file_location("check_numbers", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_every_documented_decimal_traces_to_results():
    checker = _load_checker()
    rows = checker.build_numbers()
    problems = checker.verify(rows)
    assert problems == [], "documented values not produced by results/:\n" + "\n".join(problems)
    assert len(rows) >= 50, "the canonical number block looks unexpectedly small"


def test_committed_number_block_is_current():
    """results/NUMBERS.md must be exactly what the pipeline would regenerate."""
    checker = _load_checker()
    committed = (Path(config.RESULTS) / "NUMBERS.md").read_text(encoding="utf-8")
    assert committed == checker.render(checker.build_numbers()), (
        "results/NUMBERS.md is stale; run python tools/check_numbers.py")

