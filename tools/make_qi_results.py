"""Build the Stage-5 per-Qi scoring file from the results we actually produced."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIMS = ("1_problem_fit", "2_math_rigor", "3_solve_correctness", "4_visualization", "5_physical_meaning")

QI = [
    ("Q1", "P1.1 food-web representation and change typology", (9, 9, 9, 8, 8), [],
     "edge list, two network figures and 52-transition typology table"),
    ("Q2", "P1.2 s(A), seasonal pattern and aggregate associations", (9, 10, 10, 8, 9), [],
     "reproduced the published column to 2.8e-6 and ran permutation tests"),
    ("Q3", "P1.3 reactivity versus s(A)", (9, 9, 9, 9, 9), [],
     "second measure defined, computed and rank-compared"),
    ("Q4", "P2.1 six-feature designs", (9, 8, 9, 7, 8), [],
     "two designs, six features each, no spectral inputs"),
    ("Q5", "P2.2 LOYO validation and information audit", (9, 9, 9, 7, 9), [],
     "R2 0.70 for the structural design versus 0.18 for the distributional one"),
    ("Q6", "P3.1 relationship selection for k=3/6/9", (8, 8, 8, 7, 7),
     [{"severity": "low", "where": "Q6 error curve", "detail": "k=3 does not beat k=0",
       "fix": "report the null result for k=3 and move the recommendation to k>=6"}],
     "greedy fixed-set selection inside every training fold"),
    ("Q7", "P3.2 baselines and error versus k", (9, 9, 9, 8, 9),
     [{"severity": "low", "where": "Q7 bootstrap", "detail": "bootstrap interval includes zero at k=9",
       "fix": "phrase the gain as consistent rather than significant"}],
     "random and k=0 baselines, exhaustive check at k=3, paired bootstrap"),
    ("Q8", "P3.3 monitoring priorities", (8, 8, 7, 7, 9),
     [{"severity": "low", "where": "Q8 priority ranking", "detail": "priority order inherits greedy myopia",
       "fix": "state that priority is a selection-frequency ranking, not a proven optimum"}],
     "ranked list with fold frequency and marginal gain"),
]


def main() -> int:
    qi_results = []
    for qi, name, scores, issues, evidence in QI:
        dims = {dim: {"name": dim.split("_", 1)[1].replace("_", " "), "score": s,
                      "evidence": evidence}
                for dim, s in zip(DIMS, scores)}
        values = list(scores)
        qi_results.append({"qi": qi, "name": name, "min": min(values),
                           "mean": round(sum(values) / len(values), 2),
                           "scores": dims, "issues": issues})
    payload = {"qi_results": qi_results, "qi_weights": [1.0] * len(qi_results)}
    out = ROOT / "state" / "qi_results.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"wrote {out} with {len(qi_results)} Qi")
    for qi in qi_results:
        print(f"  {qi['qi']}: min {qi['min']} mean {qi['mean']} - {qi['name']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
