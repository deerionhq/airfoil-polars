# Airfoil polars

XFOIL polars for 3,245 airfoils: the UIUC coordinate catalogue and the NACA 4-digit family.
Each airfoil is solved at 14 Reynolds numbers (20,000 to 3,000,000) and two Ncrit values (9 and 5).

[Türkçe](README.tr.md)

> These are computed results, not measurements, and they have not been validated against wind-tunnel data.
> Use them for comparison and preliminary design, not as the only basis for a final decision.

## Use

```bash
git clone --depth 1 https://github.com/deerionhq/airfoil-polars
python3 airfoil-polars/examples/read_polar.py e387 200000 9
```

The same data as Parquet tables: [huggingface.co/datasets/deerion/airfoil-polars](https://huggingface.co/datasets/deerion/airfoil-polars)

`data/index.json` lists every airfoil with its thickness `t` and camber `c` as fractions of the chord.
`data/polars/<id>.json.gz` holds one airfoil:

| Field | Meaning |
|---|---|
| `id`, `name` | file id and catalogue name |
| `src` | `uiuc` or `naca4` |
| `pts` | outline as `x0, y0, x1, y1, ...`, from the trailing edge over the upper surface and back |
| `polars.n9`, `polars.n5` | polars for Ncrit 9 and 5, keyed by Reynolds number |
| `shifted` | polars solved at a slightly different Re (3 %) because XFOIL stalled at the exact value |
| `patched` | rows re-solved at a nearby Re, as `[alpha, solved Re]` pairs |
| `teGap` | trailing edge opened by this fraction of the chord before solving |
| `dropped` | faulty source points that were removed |

A polar is a list of rows `[alpha, cl, cd, cdp, cm, xtr_upper]`. Alpha runs from -12° to 22° in 0.25° steps.
Rows that did not converge are missing, so do not assume a fixed length.

## Method

XFOIL 6.996, viscous, incompressible (Mach 0), free transition. NACA sections come from the 4-digit formula with a closed
trailing edge. Coordinates of the UIUC sections are from the archive dated 2026-02-23.

- **Trailing edge.** On 13 airfoils the surfaces touch or cross at the trailing edge and XFOIL fails. It was opened by
  0.1 % of the chord. On five sound airfoils (Re 500,000, Ncrit 9, alpha 0 to 6°) the same change moved cd by at most
  2.2 % and cl by at most 0.026.
- **Source errors.** 17 airfoils had points that are clearly wrong in the source file, such as a wrong sign or digit.
  These points were removed. Two more had a point listed twice.
- **Spikes.** 810 isolated points that jump away from both neighbours were removed.
- **False low-drag solutions.** At some exact Re values XFOIL locks onto a false solution with roughly half the real drag.
  Suspicious rows were solved again at up to four Reynolds numbers within 4 %. 6,850 rows were replaced and 1,501 were removed
  because no reliable value was found. As a check, 661 random rows were solved again at Re ±2 %: 638 matched, 22 did not
  converge both times, in 1 the two new solutions disagreed, and no false low-drag value was found.
- **Left out.** 36 catalogue entries or sections are not included: self-intersecting NACA shapes, parts of multi-element
  airfoils and similar. `tools/corrections.json` lists every exclusion and correction with its reason.

## Known limits

- XFOIL usually overpredicts maximum lift, and drag after stall is unreliable.
- Results at Re 20,000 to 50,000 are the least reliable.
- 205 of the 90,860 polars are empty and 1,297 contain a cl jump above 0.5 between neighbouring angles. The jumps can be real
  stall or a solver artefact; they were not examined one by one.
- `fx3` and `kenmar` show unusually high drag. The cause is not known.
- Some catalogue entries share the same outline under two names, for example `rae2822` and `rae69ck`.
- Only obvious coordinate errors were searched for. Smaller ones may remain.

## Rebuild

XFOIL is not included. Build it from the [official source](https://web.mit.edu/drela/Public/web/xfoil/) and put the program at `work/xfoil`.

```bash
python3 tools/prepare_catalog.py <folder with UIUC .dat files> work/uiuc-selig.txt
python3 tools/generate.py . 8
python3 tools/build_index.py .
python3 tools/check.py .
```

A full run takes days. The scripts need only the Python standard library. Spike removal and the false low-drag check are not part of `generate.py`.
Results can differ slightly between XFOIL builds: angles near the convergence limit may converge on one machine and not on another.

## License

- **Code** (`tools/`, `examples/`): [MIT](LICENSE)
- **Polars and index**: [CC BY 4.0](LICENSE-DATA). Credit "DEERION airfoil polars" with a link to this repository.
- **UIUC outlines** (`pts` where `src` is `uiuc`): from the [UIUC Airfoil Coordinates Database](https://m-selig.ae.illinois.edu/ads/coord_database.html)
  by Michael Selig and contributors. We claim no rights over them and our licenses do not cover them.

XFOIL is by Mark Drela and Harold Youngren (GPL). This project is not affiliated with them or with UIUC.
