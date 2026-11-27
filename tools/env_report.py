"""Print the runtime environment status used by this project."""
from __future__ import annotations

import importlib
import os
import sys

MODULES = ["numpy", "pandas", "matplotlib", "PIL", "openpyxl", "docx", "pptx", "scipy"]

sys.path[:0] = [p for p in os.environ.get("PYTHONPATH", "").split(";") if p]

print(f"python      {sys.version.split()[0]}  ({sys.executable})")
print(f"PYTHONPATH  {os.environ.get('PYTHONPATH', '')}")
print(f"MPLCONFIGDIR {os.environ.get('MPLCONFIGDIR', '')}")
print()
for name in MODULES:
    try:
        mod = importlib.import_module(name)
        version = getattr(mod, "__version__", "?")
        print(f"{name:12s} OK    {version}")
    except Exception as exc:  # noqa: BLE001
        print(f"{name:12s} FAIL  {type(exc).__name__}: {str(exc)[:90]}")

try:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(2, 1.2))
    ax.plot([0, 1], [0, 1])
    out = os.path.join(os.path.dirname(__file__), "..", ".render_check.png")
    fig.savefig(out, dpi=80)
    print(f"\nmatplotlib render OK -> {os.path.abspath(out)}")
except Exception as exc:  # noqa: BLE001
    print(f"\nmatplotlib render FAIL: {exc!r}")
