# Lab 06 — Engineering Validation Report

**Environment:** Python 3.12.7, Windows; web UI served with `python -m src.webapp`  
**Units:** V, mA, kΩ, K in mA/V² (`mA × kΩ = V`), all node voltages referenced to ground.  
**Tolerance:** numeric Q-point comparisons ±0.001 in printed units (`assertAlmostEqual` places=3–6
in the automated tests, places=9 for identity checks).

This report covers the five validation items from handout section 09:
**Coverage**, **Equation Consistency**, **Graphical Q-point**, **Sensitivity**, and
**Model Limits**, plus requirement traceability (ER-01–ER-06).

---

## 1. Coverage — EE01–EE09

Each preset was run through the engine and HTTP API; every case returns
`status = SATURATION`, `verified = true`, and the expected Q-point.

| Case | Device / Bias | Preset inputs (V, mA, kΩ) | Expected (mA, V, V) | Observed (IDQ, VGSQ, VDSQ) | Status | Result |
|---|---|---|---|---|---|---|
| EE01 | JFET / Fixed | VDD=15, RD=1, RG=1000, VG=−1, IDSS=8, VP=−4 | 4.5, −1, 10.5 | 4.5000, −1.0000, 10.5000 | SATURATION | PASS |
| EE02 | JFET / Self | VDD=15, RD=2, RS=1, RG=1000, IDSS=8, VP=−4 | 2, −2, 9 | 2.0000, −2.0000, 9.0000 | SATURATION | PASS |
| EE03 | JFET / Divider | VDD=15, RD=1, RS=1, R1=400, R2=100, IDSS=8, VP=−4 | 4.1270, −1.1270, 6.7460 | 4.1270, −1.1270, 6.7460 | SATURATION | PASS |
| EE04 | d-MOSFET / Fixed | VDD=15, RD=0.5, RG=1000, VG=1, IDSS=8, VP=−4 | 12.5, 1, 8.75 | 12.5000, 1.0000, 8.7500 | SATURATION | PASS |
| EE05 | d-MOSFET / Self | same as EE02 | 2, −2, 9 | 2.0000, −2.0000, 9.0000 | SATURATION | PASS |
| EE06 | d-MOSFET / Divider | VDD=15, RD=0.5, RS=0.2, R1=400, R2=100, IDSS=8, VP=−4 | 11.2660, 0.7468, 7.1138 | 11.2660, 0.7468, 7.1138 | SATURATION | PASS |
| EE07 | e-MOSFET / Fixed | VDD=15, RD=2, RG=1000, VG=4, VT=2, K=1 | 4, 4, 7 | 4.0000, 4.0000, 7.0000 | SATURATION | PASS |
| EE08 | e-MOSFET / Divider | VDD=15, RD=2, RS=0.5, R1=200, R2=100, VT=2, K=0.5 | 2, 4, 10 | 2.0000, 4.0000, 10.0000 | SATURATION | PASS |
| EE09 | e-MOSFET / Feedback | VDD=12, RD=2, RG=1000, VT=2, K=1 | 4, 4, 4 | 4.0000, 4.0000, 4.0000 | SATURATION | PASS |

Automatic checks: `tests/test_fet_engine.py::TestRequiredCases`,
`tests/test_webapp.py::test_analyze_all_nine_cases_via_api`.

---

## 2. Equation Consistency (hand calculation vs program)

At least three families are shown; values are rounded to 4 decimals in the working and
all match the program output within the stated tolerance.

### 2.1 JFET Self-Bias — EE02

Inputs: `VDD=15 V, RD=2 kΩ, RS=1 kΩ, IDSS=8 mA, VP=−4 V`.

Shockley: `ID = 8(1 − VGS/(−4))² = 8(1 + VGS/4)²`.  
Self-bias: `VGS = −ID·RS = −ID`.

```
ID = 8(1 − ID/4)² = 8(1 − ID/2 + ID²/16) = 8 − 4ID + 0.5ID²
0.5ID² − 5ID + 8 = 0
ID² − 10ID + 16 = (ID − 2)(ID − 8) = 0
```

Physical root check (`VP ≤ VGS ≤ 0`):
- `ID=2 mA → VGS=−2 V` — inside `[−4, 0]` ✓
- `ID=8 mA → VGS=−8 V` — below `VP=−4 V` ✗ rejected

```
IDQ  = 2.000 mA
VGSQ = −2.000 V
VS   = IDQ·RS = 2 mA × 1 kΩ = 2.000 V
VD   = VDD − IDQ·RD = 15 − 2×2 = 11.000 V
VDSQ = VD − VS = 9.000 V
Region: VDS >= VGS − VP → 9.000 >= −2 − (−4) = 2.000 V → SATURATION (PASS)
```

Program observed: `IDQ=2.0000 mA, VGSQ=−2.0000 V, VDSQ=9.0000 V, SATURATION` → **PASS**

### 2.2 d-MOSFET Fixed Bias (enhancement) — EE04

Inputs: `VDD=15 V, RD=0.5 kΩ, VG=+1 V, IDSS=8 mA, VP=−4 V`.

```
VGS = VG = +1.000 V   (d-MOSFET permits VGS > 0)
ID  = 8(1 − 1/(−4))² = 8(1 + 0.25)² = 8 × 1.5625 = 12.500 mA
VS  = 0 V (source grounded)
VD  = 15 − 12.5×0.5 = 8.750 V
VDS = 8.750 V
Region: VDS >= VGS − VP → 8.750 >= 1 − (−4) = 5.000 V → SATURATION (PASS)
```

Program observed: `IDQ=12.5000 mA, VGSQ=1.0000 V, VDSQ=8.7500 V, SATURATION` → **PASS**

### 2.3 d-MOSFET Voltage-Divider — EE06

Inputs: `VDD=15 V, RD=0.5 kΩ, RS=0.2 kΩ, R1=400 kΩ, R2=100 kΩ, IDSS=8 mA, VP=−4 V`.

```
VG = VDD·R2/(R1+R2) = 15×100/(400+100) = 3.000 V
VGS = VG − ID·RS = 3 − 0.2ID
ID = 8(1 + VGS/4)²
```

Substitute `ID = (3 − VGS)/0.2 = 15 − 5VGS`:

```
8(1 + VGS/2 + VGS²/16) = 15 − 5VGS
8 + 4VGS + 0.5VGS² = 15 − 5VGS
0.5VGS² + 9VGS − 7 = 0
VGS² + 18VGS − 14 = 0
VGS = (−18 ± sqrt(324 + 56))/2 = (−18 ± 19.4936)/2
```

Positive root `VGS = +0.7468 V` is valid for d-MOSFET; negative root
`VGS = −18.7468 V < VP` is rejected.

```
IDQ  = 8(1 + 0.7468/4)² = 11.2660 mA
VS   = 11.2660 × 0.2 = 2.2532 V
VD   = 15 − 11.2660 × 0.5 = 9.3670 V
VDSQ = 9.3670 − 2.2532 = 7.1138 V
Region: VDS >= VGS − VP → 7.1138 >= 0.7468 − (−4) = 4.7468 V → SATURATION (PASS)
```

Program observed: `IDQ=11.2660 mA, VGSQ=0.7468 V, VDSQ=7.1138 V, SATURATION` → **PASS**

### 2.4 e-MOSFET Fixed Bias — EE07

Inputs: `VDD=15 V, RD=2 kΩ, VG=4 V, VT=2 V, K=1 mA/V²`.

```
VGS = VG = 4.000 V > VT = 2 V → conducting
ID  = K(VGS − VT)² = 1×(4−2)² = 4.000 mA
VS  = 0 V
VD  = 15 − 4×2 = 7.000 V
VDS = 7.000 V
Region: VDS >= VGS − VT → 7.000 >= 4 − 2 = 2.000 V → SATURATION (PASS)
```

Program observed: `IDQ=4.0000 mA, VGSQ=4.0000 V, VDSQ=7.0000 V, SATURATION` → **PASS**

### 2.5 e-MOSFET Drain-to-Gate Feedback — EE09

Inputs: `VDD=12 V, RD=2 kΩ, RG=1000 kΩ, VT=2 V, K=1 mA/V²`.

```
Feedback: VGS = VD = VDD − ID·RD = 12 − 2ID   (source grounded, IG = 0)
ID = (VGS − 2)² = (10 − 2ID)² = 100 − 40ID + 4ID²
4ID² − 41ID + 100 = 0
ID = (41 ± sqrt(1681 − 1600))/8 = (41 ± 9)/8 → 6.25 mA or 4 mA
```

Check `VGS = 12 − 2ID`:
- `ID=6.25 mA → VGS=−0.5 V` ≤ `VT=2 V` — inconsistent with conducting assumption ✗
- `ID=4 mA → VGS=+4 V` > `VT=2 V` — valid ✓

```
IDQ = 4.000 mA, VGSQ = VG = VD = 4.000 V, VDSQ = 4.000 V
Region: VDS >= VGS − VT → 4.000 >= 4 − 2 = 2.000 V → SATURATION (PASS)
```

Program observed: `IDQ=4.0000 mA, VGSQ=4.0000 V, VDSQ=4.0000 V, SATURATION` → **PASS**

Additional hand checks for EE01, EE03, EE05, EE08 are included in the automated test
suite (`tests/test_fet_engine.py`) and match the values in section 1.

---

## 3. Graphical Q-point Verification

Both graphs are built in `_build_graphs()` from the same `qpoint` object that feeds the
numeric result card. Automated tests (`TestGraphsAndEquations`) verify for all EE01–EE09:

| Check | Test | Observed |
|---|---|---|
| Transfer Q marker `(x, y)` equals `(VGSQ, IDQ)` | `test_q_marker_matches_qpoint_in_both_graphs` | PASS all 9 cases |
| Load-line Q marker equals `(VDSQ, IDQ)` | `test_q_marker_matches_qpoint_in_both_graphs` | PASS all 9 cases |
| Q satisfies the device transfer equation for its family | `test_q_point_lies_on_device_transfer_curve` | PASS all 9 cases |
| Q lies on the drawn bias line segment (fixed vertical line; self/divider/feedback relation) | `test_q_point_lies_on_bias_line` | PASS all 9 cases |
| Q lies on `ID = (VDD − VDS)/(RD + RS)` | `test_q_point_lies_on_dc_drain_load_line` | PASS all 9 cases |
| Load line endpoints are `(0, VDD/(RD+RS))` and `(VDD, 0)` | `test_q_point_lies_on_dc_drain_load_line` | PASS all 9 cases |
| EE02 example values: transfer Q `(−2 V, 2 mA)`, load Q `(9 V, 2 mA)` | Section 1 + markers | PASS |

The browser UI was additionally checked interactively across all case chips, device/bias
switches, parameter edits, warning/cutoff/model-limit states and Error banner behavior;
no console errors were observed and graph markers/schematics updated with each response.
A full-page screenshot of the default EE02 view is saved at
[`docs/evidence/lab06-ee02.png`](evidence/lab06-ee02.png).

### Screenshot evidence for equation verification and model limits

Each image is a full-page screenshot of the running web UI showing the selected
preset, circuit parameters, result metrics/status, both graphs with Q markers,
schematic, and the substitution/region-check steps:

| Evidence | Image | What it shows |
|---|---|---|
| JFET equation verification | [`lab06-evidence-jfet-ee02.png`](evidence/lab06-evidence-jfet-ee02.png) | EE02 JFET Self-Bias: Shockley substitution `ID = 8(1 + VGS/4)²` with `VGS = −ID·1` → `2.000 mA / −2.000 V / 9.000 V`, SATURATION |
| d-MOSFET equation verification | [`lab06-evidence-dmosfet-ee04.png`](evidence/lab06-evidence-dmosfet-ee04.png) | EE04 d-MOSFET Fixed Bias with positive `VGS = +1 V`: `ID = 8(1 − 1/(−4))² = 12.500 mA`, `VDSQ = 8.750 V`, SATURATION |
| e-MOSFET equation verification | [`lab06-evidence-emosfet-ee07.png`](evidence/lab06-evidence-emosfet-ee07.png) | EE07 e-MOSFET Fixed Bias: square-law `ID = 1(4 − 2)² = 4.000 mA`, `VDSQ = 7.000 V`, SATURATION |
| WARNING case | [`lab06-evidence-warning-ee02-vdd6.png`](evidence/lab06-evidence-warning-ee02-vdd6.png) | EE02 with `VDD = 6 V`: `VDSQ = 0.000 V < VGS − VP = 2.000 V` → `WARNING`, not confirmed as a valid Q-point |
| CUTOFF case | [`lab06-evidence-cutoff-ee07-vg1p5.png`](evidence/lab06-evidence-cutoff-ee07-vg1p5.png) | EE07 with `VG = 1.5 V ≤ VT = 2 V` → `CUTOFF`, `IDQ = 0.000 mA`, square-law is off |

---

## 4. Sensitivity Checks

Observed values from `fet_engine.analyze()` (changes are relative to each case's preset):

| Change | Case | Observed result | Engineering interpretation |
|---|---|---|---|
| `RS: 1 → 0.5 kΩ` | EE02 | `IDQ 2.0000 → 3.0557 mA`, `VGSQ −2.0000 → −1.5279 V`, `VDSQ 9.0000 → 7.3607 V` | Smaller source degeneration raises current; bias line steepens, Q moves up the transfer curve |
| `RS: 1 → 2 kΩ` | EE02 | `IDQ 2.0000 → 1.2192 mA`, `VGSQ −2.0000 → −2.4384 V`, `VDSQ 9.0000 → 10.1231 V` | Larger RS lowers current and makes VGS more negative |
| `VDD: 15 → 6 V` | EE02 | `IDQ=2.0000, VGSQ=−2.0000, VDSQ=0.0000 V`, status `WARNING` | Self-bias current is independent of VDD, but VDS falls below `VGS−VP = 2 V`; result is flagged, `verified=false` |
| `VDD: 15 → 20 V` | EE02 | `IDQ=2.0000, VGSQ=−2.0000` unchanged; `VDSQ 9.0000 → 14.0000 V`, `SATURATION` | Higher supply raises VDS headroom without changing bias current |
| `RG: 1000 → 500 kΩ` | EE02 | `IDQ=2.0000, VGSQ=−2.0000, VDSQ=9.0000 V` unchanged | Confirms ideal `IG=0` assumption: RG does not set the Q-point |
| `VG: 4 → 3 V` | EE07 | `IDQ 4.0000 → 1.0000 mA`, `VGSQ 4 → 3 V`, `VDSQ 7 → 13 V` | e-MOSFET square-law is sensitive to overdrive `VGS−VT`; lowering VG reduces ID |
| `VT: 2 → 3 V` | EE07 | `IDQ 4.0000 → 1.0000 mA`, `VDSQ 7 → 13 V` | Higher threshold reduces overdrive and current |
| `K: 1 → 2 mA/V²` | EE07 | `IDQ 4.0000 → 8.0000 mA`, `VDSQ 7 → −1 V`, status `WARNING` | Higher K raises current; at `RD=2 kΩ` the point leaves saturation (negative VDS shown, not confirmed) |
| `VG: 4 → 1.5 V` | EE07 | `IDQ=0 mA`, `VGSQ=1.5 V`, `VDSQ=15 V`, status `CUTOFF` | Gate bias below `VT=2 V`: no channel, so the square-law is off |
| `R2: 100 → 200 kΩ` (R1=400) | EE03 | `VG 3 → 5 V`, `IDQ 4.1270 → 5.6411 mA`, `VGSQ −1.1270 → −0.6411 V`, `VDSQ 6.7460 → 3.7178 V` | Divider raises gate voltage, source current increases and VGS moves toward 0 |

Automated coverage: `TestSensitivity` and `test_ee02_sensitivity_rs_decreases_raises_current`.

---

## 5. Model Limits, Cutoff, Warning & Invalid Input

| Scenario | Input | Engine result | UI / API behavior |
|---|---|---|---|
| Saturation boundary (inclusive) | EE02 `VDD=8 V` | `VDSQ=2.0000 V = VGS−VP=2.0000 V` → `SATURATION` | Confirmed (`verified=true`) |
| Just below boundary | EE02 `VDD=7.999 V` | `VDSQ=1.999 V < 2 V` → `WARNING` | Values shown, `verified=false`, warning badge |
| Warning with zero VDS | EE02 `VDD=6 V` | `IDQ=2, VGSQ=−2, VDSQ=0` → `WARNING` | Not confirmed as valid Q-point; equation step explains the failed check |
| e-MOSFET cutoff below threshold | EE07 `VG=1.5 V` | `CUTOFF`, `IDQ=0, VGSQ=1.5, VDSQ=15` | Cutoff badge; no PASS claim; equation step says square-law is off |
| e-MOSFET cutoff at threshold | EE07 `VG=2 V` | `CUTOFF`, `IDQ=0` | Cutoff |
| e-MOSFET warning (out of saturation) | EE07 `VDD=5 V` | `IDQ=4, VGSQ=4, VDSQ=−3 V` → `WARNING` | Flagged, not confirmed |
| Feedback cutoff | EE09 `VDD=2 V` | `VDD ≤ VT` → `CUTOFF`, `IDQ=0, VGSQ=2, VDSQ=2` | Cutoff |
| Feedback cutoff at `VDD=1 V` | EE09 `VDD=1 V` | `CUTOFF`, `IDQ=0` | Cutoff |
| JFET cutoff | EE01 `VG=−4 V` or `−5 V` | `CUTOFF`, `IDQ=0` | Cutoff |
| JFET forward-biased gate | EE01 `VG=+1 V` | `MODEL_LIMIT`, `qpoint=null`, `verified=false` | Metrics show `—`, no Q markers, message explains forward-biased gate is outside Shockley model |
| JFET divider with no valid root | EE03 `R1=100, R2=400` (`VG=12 V`, `VG/RS=12 mA > IDSS=8 mA`) | `MODEL_LIMIT`, `qpoint=null` | No Q-point; message states intersection would need `VGS > 0` |
| JFET divider with `RS=0`, `VG=3 V` | EE03 `RS=0` | `MODEL_LIMIT`, `qpoint=null` | No Q-point |
| d-MOSFET enhancement allowed | EE04 `VG=0 V` or `+2 V` | `VG=0 → ID=8 mA`; `VG=2 → ID=18 mA`, both conduct with Shockley model | Confirmed if saturation holds (positive VGS allowed) |
| d-MOSFET cutoff | EE04 `VG=−4 V` | `CUTOFF`, `IDQ=0` | Cutoff |
| e-MOSFET divider below threshold | EE08 `VT=6 V` (`VG=5 V`) | `CUTOFF`, `IDQ=0, VGSQ=5 V` | Cutoff |
| Invalid parameter | `VP=+4 V`, `VP=0`, `K≤0`, `VT≤0`, `VDD≤0`, `RD≤0`, missing key, non-numeric / NaN / Inf | `ParameterError` → HTTP 400 `{ok:false,error}` | Error banner clears result; no stale Q-point remains |
| Grounded-source constraint violated | Fixed/feedback with `RS=1` or `RS="x"` | `ParameterError` → HTTP 400 | Error banner; input not accepted |
| Unsupported combination | `jfet/feedback`, `dmosfet/feedback`, `emosfet/self` | `ParameterError` → HTTP 400 | Corresponding bias button disabled in UI |
| Non-finite / oversized / malformed HTTP requests | empty body, invalid JSON, JSON array, missing device, >100 kB body | HTTP 400 or 413 with `{ok:false,error}` | Error JSON |

Automated coverage: `TestStatusSemantics`, `TestPhysicalRoots`, `TestValidation`,
`test_invalid_inputs_return_400_with_error`, `test_malformed_requests_are_rejected`,
`test_oversized_body_returns_413`.

---

## 6. Verification Commands & Evidence

```text
> python -m unittest discover -s tests
..............................................................................
----------------------------------------------------------------------
Ran 83 tests in 1.xxx s
OK
```

All Lab 05 tests (19) plus the new Lab 06 engine/API tests are included.

Additional checks:

```text
> node --check web/app.js && node --check web/charts.js && node --check web/schematic.js
(exit 0, no syntax errors)

> python -m src.webapp --port 8000 --no-open
Lab 06 - FET Bias & Q-Point Analyzer
Serving ...\web
Open: http://localhost:8000/
```

Browser verification recorded during development:

- All 9 case chips (EE01–EE09) load with correct status badge, metrics, node voltages,
  Q labels, schematic and both SVG charts; no console errors.
- The **Calculate Q-point** submit button cancels any pending debounce and submits the
  current values immediately; verified by editing `VDD 15→20` and clicking it, which
  updated `VDSQ 9.000→14.000 V`.
- Changing EE02 `RG 1000→500` leaves Q unchanged; `RS 1→0.5` yields IDQ=3.056 mA,
  VGSQ=−1.528 V, VDSQ=7.361 V; `VDD 15→6` gives WARNING (IDQ=2 mA, VDSQ=0).
- EE07 `VG=1.5` gives CUTOFF (IDQ=0, VGSQ=1.5, VDSQ=15); `VDD=5` gives WARNING
  (VDSQ=−3 V); EE01 `VG=1` gives MODEL_LIMIT with `—` metrics and no Q marker.
- Blank/non-numeric field shows "Enter a valid number for VP (V)." and clears metrics;
  reset restores EE02 to 2 mA / −2 V / 9 V.
- Device and bias switching auto-selects a supported preset (e.g. e-MOSFET →
  EE07 Fixed; Feedback → EE09; JFET → EE01 Fixed) and disables unsupported bias buttons.

### Requirement traceability summary

| Requirement | Evidence in this repo |
|---|---|
| ER-01 Live recalculation | engine/API tests for live parameter changes; `app.js` debounce + sequence guard; browser edit checks |
| ER-02 Refuse invalid/out-of-model confirmation | `CUTOFF`, `WARNING`, `MODEL_LIMIT` and validation tests; UI error banner and `verified` flag; no Q-point for `MODEL_LIMIT` |
| ER-03 Units & reference | `units` block assertion; labels and model notes state V/mA/kΩ/mA·V⁻² and ground reference |
| ER-04 Graph–calculation consistency | marker/curve/bias/load-line tests for all 9 cases; SVG charts rendered from same JSON |
| ER-05 Usable UI & schematic | static route tests, API tests, device-aware schematic implementation, browser interaction evidence |
| ER-06 Engineering explanation & evidence | numeric equation-step assertions; this validation report with hand working; not merely a PASS label |

All checks above were executed on the final code; see the final test run output in the
conversation/commit evidence.
