# Data provenance

**Package.** FRED 1138.0 — *Lake Constance, Mass-balanced quantitative food webs
with 8 trophic guilds and indices for energetics and stability*.
Leibniz Institute of Freshwater Ecology and Inland Fisheries (IGB).
DOI: <https://doi.org/10.18728/igb-fred-1138.0>, released by Ursula Gaedke
under **CC BY 4.0**.

Companion paper: Gaedke, U., Li, X., Guill, C., Hemerik, L., de Ruiter, P. C.
(2025). *Seasonal Shifts in Trophic Interaction Strength Drive Stability of
Natural Food Webs.* Ecology Letters 28, e70075.
<https://doi.org/10.1111/ele.70075>

## Files used

| Local file | FRED id | Rows | Role |
|---|---|---|---|
| `D1_Fluxes_Interaction_strength.xlsx` | 6900 | 1,239 | **source of the matrices** (21 candidate relationships x 59 phases) |
| `D2_Jacobian_matrices.xlsx` | 6901 | 533 | published 8x8 blocks, stored **transposed** — cross-check only |
| `D3_Biomasses_and_rates_of_guilds.xlsx` | 6902 | 413 | biomass of the seven plankton guilds — background and totals |
| `D4_Stability_indices.xlsx` | 6904 | 59 | published Real(lambda) and loop columns — cross-check only |

## Integrity

Retrieved 2026-11-27. SHA-256 of the copies used for every number in
`results/`:

```
106b489833ff464e4a8966a533588a4aa053b086183f0aa0f7dce8696a011717  D1_Fluxes_Interaction_strength.xlsx
48ecb314824fd4963b45f6d78e7e5f626f1a7614ef43adfbf16e5cb190c62f9b  D2_Jacobian_matrices.xlsx
28bf243ed2517fa9e13474fc87dccaa7a1a02632cc5beecd14f8c37449fc7ae2  D3_Biomasses_and_rates_of_guilds.xlsx
00678a416e77b47a8707095b7014ef1ed4e7483a0b85664c6f5adc22936fc3b5  D4_Stability_indices.xlsx
```

`python data/fetch.py` re-downloads and checks these hashes. The raw files are
not committed so that the repository stays small; the licence allows
redistribution with attribution.

## Known data quirks (all handled in code, all tested)

1. **One missing flux**: 1993 phase 2, prey 5 (rotifers) -> predator 7
   (carnivorous crustaceans). Its two strengths are genuine zeros. The phase stays
   in every analysis; it is excluded only from total-flux comparisons.
2. **D2 is transposed** relative to the column-vector convention; `tests/test_reference.py`
   asserts `A == D2.T` to 5e-6.
3. **D4 carries trailing empty rows**; the reader filters them and keeps 59 phases.
4. **No phase-resolved fish biomass**: guild 8 is absent from D3. The published
   constant 752 mgC m^-2 is used only when a total that includes fish is needed,
   and the result is reported both ways.
5. **Phase numbers are not months**; phase durations differ. No synthetic phases
   are created.
