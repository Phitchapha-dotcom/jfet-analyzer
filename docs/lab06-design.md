# Lab 06 — FET Bias & Q-Point Analyzer: Design Document

**Course:** ENG29 2121 Computer Programming for Electrical Engineers  
**Assignment:** Lab 06 — FET Bias & Q-Point Analyzer (Student-designed Web Interface)  
**Scope:** N-channel DC bias analysis for JFET, d-MOSFET and e-MOSFET across 9 required
Device–Bias combinations (EE01–EE09).

This document traces the Lab 06 handout sections **01–09** to the implementation. Evidence
against reference equations and test output is recorded separately in
[`lab06-validation.md`](lab06-validation.md).

---

## 01 / Electronic Engineering Problem

Lab 05 provided a CLI for one circuit only (N-channel JFET, self-bias, Shockley transfer
curve). Lab 06 extends the same repository into an interactive **FET Bias & Q-Point
Analyzer** that:

- solves the DC operating point `(IDQ, VGSQ, VDSQ)` plus node voltages `VG, VS, VD` for
  three FET families and four bias methods;
- recalculates live whenever a parameter changes (ER-01);
- refuses to confirm invalid or out-of-model results (ER-02);
- keeps units and voltage references consistent (ER-03);
- draws the Transfer Characteristic + Bias Line and the DC Drain Load Line with the
  calculated Q-point marked (ER-04);
- presents a usable Web UI with a device-aware, bias-aware schematic (ER-05);
- documents engineering reasoning and verification evidence rather than reporting
  "AI says PASS" (ER-06).

The existing Lab 05 CLI (`src/jfet_model.py`, `src/self_bias.py`, `src/main.py`) and its
tests remain intact. The new Lab 06 engine is independent and is the single source of
truth for the web application.

---

## 02 / FET Device & Bias Coverage

### Device models

| Device key | Family | Transfer model | Valid model range |
|---|---|---|---|
| `jfet` | N-channel JFET | `ID = IDSS (1 − VGS/VP)²` | `VP ≤ VGS ≤ 0` (reverse-biased gate only) |
| `dmosfet` | N-channel d-MOSFET | `ID = IDSS (1 − VGS/VP)²` | `VGS ≥ VP`, including `VGS = 0` and `VGS > 0` (enhancement) |
| `emosfet` | N-channel e-MOSFET | `ID = K (VGS − VT)²` for `VGS > VT` | `VGS > VT` conducts; `VGS ≤ VT` is Cutoff |

### Required Device–Bias matrix (EE01–EE09)

Only the 9 combinations required by the handout are enabled. The UI disables the
unsupported combinations (JFET/d-MOSFET feedback, e-MOSFET self-bias); the API rejects
them with a 400 error.

| Case | Device | Bias | Preset inputs | Expected Q-point |
|---|---|---|---|---|
| EE01 | JFET | Fixed Bias | `VDD=15, RD=1, RG=1000, VG=−1, IDSS=8, VP=−4` | `IDQ=4.5 mA, VGSQ=−1 V, VDSQ=10.5 V` |
| EE02 | JFET | Self-Bias | `VDD=15, RD=2, RS=1, RG=1000, IDSS=8, VP=−4` | `IDQ=2 mA, VGSQ=−2 V, VDSQ=9 V` |
| EE03 | JFET | Voltage-Divider | `VDD=15, RD=1, RS=1, R1=400, R2=100, IDSS=8, VP=−4` | `IDQ=4.1270 mA, VGSQ=−1.1270 V, VDSQ=6.7460 V` |
| EE04 | d-MOSFET | Fixed Bias | `VDD=15, RD=0.5, RG=1000, VG=+1, IDSS=8, VP=−4` | `IDQ=12.5 mA, VGSQ=1 V, VDSQ=8.75 V` |
| EE05 | d-MOSFET | Self-Bias | same as EE02 | `IDQ=2 mA, VGSQ=−2 V, VDSQ=9 V` |
| EE06 | d-MOSFET | Voltage-Divider | `VDD=15, RD=0.5, RS=0.2, R1=400, R2=100, IDSS=8, VP=−4` | `IDQ=11.2660 mA, VGSQ=0.7468 V, VDSQ=7.1138 V` |
| EE07 | e-MOSFET | Fixed Bias | `VDD=15, RD=2, RG=1000, VG=4, VT=2, K=1` | `IDQ=4 mA, VGSQ=4 V, VDSQ=7 V` |
| EE08 | e-MOSFET | Voltage-Divider | `VDD=15, RD=2, RS=0.5, R1=200, R2=100, VT=2, K=0.5` | `IDQ=2 mA, VGSQ=4 V, VDSQ=10 V` |
| EE09 | e-MOSFET | Drain-to-Gate Feedback | `VDD=12, RD=2, RG=1000, VT=2, K=1` | `IDQ=4 mA, VGSQ=4 V, VDSQ=4 V` |

Units: voltage **V**, current **mA**, resistance **kΩ**, conduction parameter **K** in
**mA/V²**. `mA × kΩ = V`. All node voltages are referenced to circuit ground (0 V).

---

## 03 / Engineering Inputs & Validation

Inputs exposed by the UI/API per combination:

| Group | Parameters |
|---|---|
| Circuit | `VDD`, `RD`; plus `VG`/`RG` (fixed), `RS`/`RG` (self), `RS`/`R1`/`R2` (divider), `RG` (feedback) |
| JFET / d-MOSFET | `IDSS` (mA), `VP = VGS(off)` (V, must be `< 0`) |
| e-MOSFET | `VT` (V, must be `> 0`), `K` (mA/V², must be `> 0`) |

Validation rules (`src/fet_engine.py`, `canonicalize`):

- all values must be finite JSON numbers (booleans and numeric strings are rejected);
- `VDD, RD, RS (self), RG, IDSS, K, VT, R1, R2 > 0`; `RS ≥ 0` for divider;
- fixed bias and drain feedback require a grounded source (`RS` absent or exactly `0`);
- `VP < 0`;
- unknown devices/biases and unsupported Device–Bias pairs are rejected;
- inputs are not mutated; the result echoes the canonical parameters used.

On the web UI, an empty or non-numeric field immediately clears the displayed Q-point
and shows an error banner. Server-side validation errors also clear the result and show
the specific message, so stale values are never left visible for invalid input (ER-01,
ER-02).

`RG` is modelled as an ideal gate resistor (`IG ≈ 0`): it carries no DC current and does
not affect the Q-point. This is stated in the parameter help, model note, schematic, and
equation steps, and is verified by a test (ER-06).

---

## 04 / Equations & Operating Region

### Bias relations

| Bias | Relation | Gate node |
|---|---|---|
| Fixed | `VGS = VG` (source grounded, `RS = 0`) | `VG = VG` supply |
| Self-Bias | `VGS = −ID·RS` | `VG = 0 V` via `RG` |
| Voltage-Divider | `VG = VDD·R2/(R1+R2)`, `VGS = VG − ID·RS` | `VG = divider value` |
| Drain-to-Gate Feedback | `IG = 0 ⇒ VG = VD`; source grounded ⇒ `VGS = VD = VDD − ID·RD` | `VG = VD` |

### Node voltages and operating region

```
VS  = IDQ · RS
VD  = VDD − IDQ · RD
VG  = VG (fixed) | 0 (self) | VDD·R2/(R1+R2) (divider) | VD (feedback)
VGS = VG − VS
VDS = VD − VS = VDD − IDQ( RD + RS )
```

Region check (saturation / active model validity):

- JFET and d-MOSFET: `VDS ≥ VGS − VP`
- e-MOSFET: `VDS ≥ VGS − VT`

### Solvers and physical root selection

All nonlinear solutions use bisection on a residual bracketed over the physical interval;
the solver never selects a quadratic root outside the model range.

| Combination | Residual solved | Bracket / rejection |
|---|---|---|
| Fixed | closed form from `VGS = VG` | JFET `VG > 0` → `MODEL_LIMIT` (no Q-point); JFET/e-MOSFET `VG ≤ cutoff` → `CUTOFF` |
| Self-Bias (JFET/d-MOSFET) | `ID(VGS) + VGS/RS = 0` | `[VP, 0]`; selects e.g. EE02 `ID=2 mA`, rejecting the mathematical `8 mA` root (`VGS=−8 V < VP`) |
| Divider JFET | `ID(VGS) + (VGS − VG)/RS = 0` | `[VP, 0]`; if `VG/RS > IDSS`, the root needs `VGS > 0` → `MODEL_LIMIT`. `RS=0` uses `VGS=VG`; positive VG → `MODEL_LIMIT` |
| Divider d-MOSFET | same residual, upper bracket extended into positive VGS | `[VP, hi]`; positive `VGS` allowed down to cutoff at `VGS ≤ VP` |
| Divider e-MOSFET | `K(VGS−VT)² + (VGS−VG)/RS = 0` | `VG ≤ VT` → `CUTOFF`; otherwise bracket `[VT, VG]`; picks EE08 `VGS=4 V` |
| Feedback e-MOSFET | `K(VGS−VT)² − (VDD−VGS)/RD = 0` | `[VT, VDD]`; `VDD ≤ VT` → `CUTOFF`; picks EE09 `VGS=4 V`, rejecting the non-physical `6.25 mA` root (`VGS=−0.5 V < VT`) |

`ID(VGS) = 0` for `VGS ≤ VP` (Shockley) or `VGS ≤ VT` (e-MOSFET), so cutoff points have
consistent node voltages with `IDQ = 0`.

---

## 05 / Results, Status Semantics & Units

Every successful analysis returns:

- `IDQ` (mA), `VGSQ` (V), `VDSQ` (V)
- node voltages `VG`, `VS`, `VD` (V, referenced to ground)
- device, model label and bias method
- operating status, explanation message, and `verified` flag
- equation working (`equations.steps` with numeric substitutions)
- graph payloads (`graphs.transfer`, `graphs.load`)
- units/reference block

| Status | Meaning | `verified` | `qpoint` | UI behavior |
|---|---|---|---|---|
| `SATURATION` | Conducting and `VDS ≥ VGS − cutoff` | `true` | present | Confirmed Q-point, PASS region check |
| `CUTOFF` | `VGS ≤ VP` (JFET/d-MOSFET) or `VGS ≤ VT` (e-MOSFET) | `false` | present with `IDQ=0` | Cutoff badge; not a conducting Q-point; no PASS claim |
| `WARNING` | Algebraically solved, but `VDS < VGS − cutoff` (outside saturation / triode not modelled) | `false` | present, `region_ok=false` | Warning badge; values shown for analysis only and explicitly not confirmed |
| `MODEL_LIMIT` | No valid physical Q-point (e.g. JFET needing `VGS > 0`) | `false` | `null` | Metrics show `—`; no graph Q marker; explanation of why no Q-point exists |

Invalid input is handled as a validation error (HTTP 400 JSON `{ok:false,error}` or a
local UI error banner), never as a successful result.

The UI displays units next to every input and metric, states the global convention
(`V, mA, kΩ, K in mA/V², ground reference, mA × kΩ = V`), and every number shown in the
result card, node strip, schematic labels, equations and graphs comes from the same
`analyze()` response (ER-01, ER-03).

---

## 06 / Graphs

Both plots are hand-built SVG (no chart library):

1. **Transfer Characteristic + Bias Line** — `VGS (V)` vs `ID (mA)`
   - device curve sampled from the same transfer equation (241 points across the
     displayed domain);
   - fixed bias drawn as a vertical line at `VGS = VG`; self-bias/divider/feedback drawn
     as the clipped bias relation line;
   - cutoff band and (where the domain includes positive VGS for JFET) an invalid-region
     band;
   - Q marker at `(VGSQ, IDQ)` from the solved result.
2. **DC Drain Load Line** — `VDS (V)` vs `ID (mA)`
   - line from `(0, VDD/(RD+RS))` to `(VDD, 0)`;
   - Q marker at `(VDSQ, IDQ)`.

For `CUTOFF` and `WARNING` the marker shows the computed point while the status badge
states that it is not a verified conducting Q-point. For `MODEL_LIMIT`, no Q marker is
drawn.

Tests verify that the Q marker equals the calculated `qpoint` in both graphs, lies on
the device transfer curve, lies on the drawn bias-line segment, and lies on the drain
load line (ER-04).

---

## 07 / Web UI & Interaction

### Architecture

- **Backend:** Python standard library only — `ThreadingHTTPServer` in `src/webapp.py`,
  analysis engine in `src/fet_engine.py`.
- **Frontend:** static HTML/CSS/vanilla JS in `web/`, no external libraries or network
  dependencies.
- **Single source of truth:** all equations, solvers, status messages, equation steps and
  graph geometry come from `fet_engine.analyze()`; the browser only renders the JSON.

```
Browser (web/index.html, app.js, charts.js, schematic.js)
   │  GET /api/cases  → presets, device/bias metadata
   │  POST /api/analyze {device, bias, params}
   ▼
src/webapp.py  (stdlib HTTP server, static routes)
   ▼
src/fet_engine.py  (validation → solver → region check → steps + graphs)
```

### Interaction design

- The page opens directly on **Circuit selection**: FET family and bias method segmented
  controls with unsupported combinations disabled. There is no EE01–EE09 case grid; the
  user selects the circuit topology and enters the values for each case in the parameter
  fields. Selecting a circuit loads typical starting values for that topology, which can
  be overwritten freely. `Reset values` restores those typical values for the selected
  circuit.
- Parameter fields are generated from the relevant circuit/device keys. Editing a field
  triggers a debounced (90 ms) request; invalid local input immediately clears the
  result and highlights the field. A prominent **Calculate Q-point** submit button (and
  pressing Enter in the form) cancels any pending debounce and submits the current values
  immediately; if a field is invalid, it refocuses the field and keeps the error state.
  The result identity shows the device and bias method (no case number).
- A monotonically increasing request sequence number discards stale responses so fast
  edits cannot leave an older result on screen (ER-01).
- Result panel shows status badge, device/bias identity, message, IDQ/VGSQ/VDSQ
  metrics, node strip (`VG`, `VS`, `VD`, region comparison), equation steps, graphs and
  schematic.

### Schematic

`web/schematic.js` draws an SVG schematic from the current device/bias/parameters:

- supply rail with `VDD`, drain resistor `RD`, drain/gate/source terminals;
- FET symbol: JFET gate arrow, d-MOSFET continuous channel with insulated gate,
  e-MOSFET broken channel (enhancement);
- fixed bias `VG` source polarity flips for negative/positive gate bias;
- self-bias gate through `RG` to ground with source resistor `RS`;
- voltage divider with `R1`, `R2`, computed `VG` label and source resistor;
- drain-to-gate feedback resistor from gate to drain with `IG ≈ 0 → VG = VD`;
- grounded-source cases show `RS = 0 (source grounded)`.

### HTTP API

| Method & path | Purpose |
|---|---|
| `GET /` | `web/index.html` |
| `GET /styles.css`, `/app.js`, `/charts.js`, `/schematic.js`, `/favicon.svg` | static assets |
| `GET /api/cases` | 9 presets + device/bias metadata |
| `GET /api/health` | `{ok: true, service: "fet-bias-analyzer-lab06"}` |
| `POST /api/analyze` | body `{device, bias, params}` → analysis JSON; 400 on validation error, 413 on oversized body |

Run: `python -m src.webapp` (options `--host`, `--port`, `--no-open`, `--verbose`).

---

## 08 / Common Reference Inputs

The nine presets are defined in `CASES` in `src/fet_engine.py` and served by
`GET /api/cases`; the EE01–EE09 table in section 02 is the authoritative summary.
Highlights required by the handout:

- **EE02** (`VDD=15, RD=2, RS=1, IDSS=8, VP=−4`): Shockley curve intersects the self-bias
  line at `VGS=−2 V, ID=2 mA`; drain load line gives `VDS=9 V`.
- **EE03**: divider `VG = 3 V`; physical root gives `VGS = −1.127 V, ID = 4.127 mA`
  (the second quadratic root needs `VGS = −8.873 V < VP` and is rejected).
- **EE04**: d-MOSFET fixed bias with positive `VGS = +1 V` is allowed and gives
  `ID = 12.5 mA`.
- **EE06**: d-MOSFET divider gives positive `VGS = +0.7468 V`, `ID = 11.2660 mA`,
  `VDS = 7.1138 V` (PASS saturation).
- **EE07**: e-MOSFET fixed bias uses threshold square-law (`ID = K(VGS−VT)²`); lowering
  `VG` to `1.5 V` (< `VT = 2 V`) produces Cutoff with `ID = 0`.
- **EE08**: e-MOSFET divider gives `VG = 5 V`, `VGS = 4 V`, `ID = 2 mA`, `VDS = 10 V`.
- **EE09**: e-MOSFET drain-to-gate feedback gives `VG = VD = VGS = 4 V`, `ID = 4 mA`,
  `VDS = 4 V` (`VDD=12, RD=2`).
- **EE01/EE05**: JFET fixed bias (`ID=4.5 mA`) and d-MOSFET self-bias (same as EE02)
  are covered to complete the 9-case matrix.
- Lowering `VDD` on EE02 (e.g. `VDD=6 V`) yields `ID=2 mA, VGS=−2 V, VDS=0 V`; the
  region check fails (`0 < 2 V`) and the result is flagged `WARNING`, not confirmed as a
  valid saturation Q-point.

---

## 09 / Engineering Validation & Traceability

Detailed evidence is in [`lab06-validation.md`](lab06-validation.md). Requirement
traceability:

| Requirement | Implementation | Verification evidence |
|---|---|---|
| ER-01 live results tied to current input | `app.js` debounce + request sequence; `fet_engine.analyze()` per request; invalid fields clear result | `test_webapp.test_analyze_ee02_live_change`, `TestSensitivity` tests, browser interaction tests (RS/VDD/VG edits, reset, RG invariance) |
| ER-02 never confirm invalid/out-of-model results | validation errors; `CUTOFF`, `WARNING`, `MODEL_LIMIT` statuses; `verified` only for `SATURATION`; no Q-point on `MODEL_LIMIT` | `TestStatusSemantics`, `TestValidation`, `TestPhysicalRoots`, UI status behaviors |
| ER-03 consistent units/reference | units in UI labels, `units` block in API, ground-referenced node equations | `test_units_and_reference_are_reported`, `test_node_voltages_and_identity_equations` |
| ER-04 graph Q-point matches calculation | single engine builds curve, bias line, load line and Q markers from the same Q-point | `TestGraphsAndEquations` (marker match, curve/bias/load-line consistency), browser SVG checks |
| ER-05 usable UI with correct schematic | responsive static UI, circuit selection (device/bias) with editable parameter fields, device/bias-aware SVG schematic | static asset/API tests (including no EE case grid), browser verification across all 9 circuit combinations, device/bias switching, warning/cutoff/model-limit states |
| ER-06 engineering explanation/evidence, not just "AI says PASS" | explicit equation steps with substitutions, model-scope notes, validation doc with hand working and test evidence | `lab06-validation.md`, `test_equations_include_substitutions_for_each_case`, `test_cutoff_and_model_limit_explanations_are_not_just_pass` |

### Known model limits (documented in UI and docs)

- Ideal DC model only; no AC, transient, temperature, channel-length modulation, or
  SPICE-level effects.
- Saturation model only; if `VDS < VGS − cutoff`, the triode region is not solved and the
  result is flagged `WARNING` rather than silently accepted.
- JFET gate forward bias (`VGS > 0`) is rejected as outside the Shockley model.
- `RG` is ideal (`IG = 0`), so it affects neither Q-point nor node voltages.
- Lab 05 CLI remains available for the original single-case JFET self-bias workflow.
