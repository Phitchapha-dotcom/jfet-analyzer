# JFET Analyzer PoC Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** สร้าง CLI Python ที่คำนวณ Transfer Curve และ Self-Bias Q-point ของ N-channel JFET พร้อมกราฟและ warning ตาม `docs/design.md`

**Architecture:** แยก `jfet_model.py` (สมการ Transfer) / `self_bias.py` (Q-point + region check) / `main.py` (argparse + orchestrate + plot) — ฟังก์ชันเล็ก หน่วยชัด (mA / kΩ / V)

**Tech Stack:** Python 3 (stdlib: `argparse`, `unittest`), `matplotlib`

**Spec:** `docs/design.md`

## Global Constraints

- หน่วยทั้งระบบ: กระแส **mA**, ความต้านทาน **kΩ**, แรงดัน **V** (`mA × kΩ = V`) — ไม่แปลงเป็น SI ภายใน
- ค่าที่ใช้ได้: `idss > 0`, `vp < 0`, `vdd > 0`, `rd > 0`, `rs > 0`; ถ้าผิด → `ValueError`/error แล้วหยุด ไม่คำนวณต่อ
- Shockley ใช้เฉพาะ `vp ≤ vgs ≤ 0`; `vgs ≤ vp` → `ID = 0` (cutoff); `vgs > 0` → `ValueError` (out-of-model)
- Saturation: `vds ≥ vgs − vp`; ถ้าไม่ผ่าน → `valid=False` + `message` มีคำว่า `outside saturation model`
- Transfer sweep จาก `vp → 0` จำนวน **101 จุด** รวมหัว–ท้าย
- CLI คำสั่งเดียวทำทั้ง Transfer + Q-point; `argparse` defaults: `idss=8`, `vp=-4`, `vdd=15`, `rd=2`, `rs=1`
- บันทึกกราฟที่ `outputs/transfer_curve.png`
- Dependency เพิ่มได้แค่ `matplotlib`; ห้ามใช้ web framework / ngspice; ห้ามแตะ BJT repository เดิม
- Tolerance ตรวจผล: `0.01` ในหน่วย mA/V

## Review Focus

1. `rs ≤ 0` → หารศูนย์/ไม่มีไบแอส → ต้องถูก reject ก่อนคำนวณ (Task 3)
2. `vp ≥ 0` (สับสนเครื่องหมายกับตำราที่ใช้ |VP|) → ต้อง error ไม่คำนวณต่อ (Task 1)
3. `vdd` ต่ำ → `vds` ไม่ถึง saturation → ต้อง `WARNING`/`valid=False` ไม่ใช่รายงานว่าใช้ได้ (Task 3, Task 4)
4. `vgs` ที่ขอบ `vp` และ `0` → ต้องได้ `0` และ `idss` แม่นยำ (Task 1, Task 2)
5. `idss ≤ 0` → เส้นแบน/ติดลบ → ต้อง reject (Task 1)

---

### Task 1: Transfer current `id_current()` + JFET validation

**Files:**
- Create: `src/__init__.py`
- Create: `src/jfet_model.py`
- Create: `tests/__init__.py`
- Test: `tests/test_jfet_model.py`

**Interfaces:**
- Produces:
  - `id_current(vgs_v: float, idss_ma: float, vp_v: float) -> float` — คืน `ID` เป็น mA
  - `validate_jfet_params(idss_ma: float, vp_v: float) -> None` — raise `ValueError` ถ้า `idss_ma <= 0` หรือ `vp_v >= 0`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_jfet_model.py
import unittest
from src.jfet_model import id_current, validate_jfet_params


class TestIdCurrent(unittest.TestCase):
    def test_j1_vgs_zero_equals_idss(self):
        self.assertAlmostEqual(id_current(0.0, 8.0, -4.0), 8.0, places=6)

    def test_j2_vgs_equals_vp_is_cutoff(self):
        self.assertAlmostEqual(id_current(-4.0, 8.0, -4.0), 0.0, places=6)

    def test_j3_vgs_minus_two(self):
        self.assertAlmostEqual(id_current(-2.0, 8.0, -4.0), 2.0, places=6)

    def test_below_vp_is_cutoff(self):
        self.assertEqual(id_current(-5.0, 8.0, -4.0), 0.0)

    def test_positive_vgs_raises(self):
        with self.assertRaises(ValueError):
            id_current(0.5, 8.0, -4.0)


class TestValidate(unittest.TestCase):
    def test_idss_must_be_positive(self):
        with self.assertRaises(ValueError):
            validate_jfet_params(0.0, -4.0)

    def test_vp_must_be_negative(self):
        with self.assertRaises(ValueError):
            validate_jfet_params(8.0, 4.0)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s tests -v`
Expected: FAIL — `ModuleNotFoundError`/`ImportError` (ยังไม่มี `src/jfet_model.py`)

- [ ] **Step 3: Implement in `src/jfet_model.py`**

Behavior:
- `validate_jfet_params`: ถ้า `idss_ma <= 0` → `raise ValueError("IDSS must be > 0")`; ถ้า `vp_v >= 0` → `raise ValueError("VP must be negative for N-channel JFET")`
- `id_current`: ถ้า `vgs_v > 0` → `raise ValueError("VGS > 0 is outside the N-channel JFET model")`; ถ้า `vgs_v <= vp_v` → `return 0.0`; ไม่งั้น `return idss_ma * (1 - vgs_v / vp_v) ** 2`
- สร้าง `src/__init__.py` และ `tests/__init__.py` เป็นไฟล์ว่าง

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s tests -v`
Expected: PASS (7 tests)

- [ ] **Step 5: Commit**

```bash
git add src/__init__.py src/jfet_model.py tests/__init__.py tests/test_jfet_model.py
git commit -m "feat: JFET transfer current and parameter validation"
```

---

### Task 2: Transfer curve sampling `transfer_curve()`

**Files:**
- Modify: `src/jfet_model.py`
- Test: `tests/test_jfet_model.py` (เพิ่ม class ใหม่)

**Interfaces:**
- Consumes: `id_current(vgs_v, idss_ma, vp_v)`
- Produces: `transfer_curve(idss_ma: float, vp_v: float, n_points: int = 101) -> list[tuple[float, float]]` — คืน `[(vgs_v, id_ma), ...]` จาก `vp` ถึง `0`

- [ ] **Step 1: Write the failing test** (ต่อท้าย `tests/test_jfet_model.py`)

```python
from src.jfet_model import transfer_curve


class TestTransferCurve(unittest.TestCase):
    def test_has_101_points(self):
        curve = transfer_curve(8.0, -4.0)
        self.assertEqual(len(curve), 101)

    def test_endpoints_are_vp_and_zero(self):
        curve = transfer_curve(8.0, -4.0)
        self.assertAlmostEqual(curve[0][0], -4.0, places=6)
        self.assertAlmostEqual(curve[-1][0], 0.0, places=6)

    def test_first_is_cutoff_last_is_idss(self):
        curve = transfer_curve(8.0, -4.0)
        self.assertAlmostEqual(curve[0][1], 0.0, places=6)
        self.assertAlmostEqual(curve[-1][1], 8.0, places=6)

    def test_monotonic_non_decreasing(self):
        ids = [id_ma for _, id_ma in transfer_curve(8.0, -4.0)]
        self.assertTrue(all(b >= a - 1e-9 for a, b in zip(ids, ids[1:])))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s tests -v`
Expected: FAIL — `ImportError: cannot import name 'transfer_curve'`

- [ ] **Step 3: Implement in `src/jfet_model.py`**

- `step = (0.0 - vp_v) / (n_points - 1)`
- สร้าง list `[(vp_v + i * step, id_current(vp_v + i * step, idss_ma, vp_v)) for i in range(n_points)]`
- เรียก `validate_jfet_params` ก่อนสร้างข้อมูล

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s tests -v`
Expected: PASS (11 tests)

- [ ] **Step 5: Commit**

```bash
git add src/jfet_model.py tests/test_jfet_model.py
git commit -m "feat: transfer curve sampling over VP..0"
```

---

### Task 3: Self-Bias Q-point `self_bias_qpoint()` + region check

**Files:**
- Create: `src/self_bias.py`
- Test: `tests/test_self_bias.py`

**Interfaces:**
- Consumes: `jfet_model.id_current(vgs_v, idss_ma, vp_v)`
- Produces:
  - `validate_circuit_params(vdd_v: float, rd_kohm: float, rs_kohm: float) -> None` — raise ถ้าค่าใด `<= 0`
  - `check_region(vds_v: float, vgs_v: float, vp_v: float) -> tuple[bool, float]` — คืน `(is_saturation, required_min)` โดย `required_min = vgs_v - vp_v`
  - `self_bias_qpoint(vdd_v: float, rd_kohm: float, rs_kohm: float, idss_ma: float, vp_v: float) -> dict` — คืน `{idq_ma, vgsq_v, vdsq_v, region, valid, message}`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_self_bias.py
import unittest
from src.self_bias import check_region, self_bias_qpoint, validate_circuit_params


class TestSelfBias(unittest.TestCase):
    def test_j4_qpoint_is_valid_saturation(self):
        q = self_bias_qpoint(15.0, 2.0, 1.0, 8.0, -4.0)
        self.assertAlmostEqual(q["idq_ma"], 2.0, places=4)
        self.assertAlmostEqual(q["vgsq_v"], -2.0, places=4)
        self.assertAlmostEqual(q["vdsq_v"], 9.0, places=4)
        self.assertTrue(q["valid"])
        self.assertEqual(q["region"], "Saturation")

    def test_j5_low_vdd_gives_warning(self):
        q = self_bias_qpoint(6.0, 2.0, 1.0, 8.0, -4.0)
        self.assertAlmostEqual(q["idq_ma"], 2.0, places=4)
        self.assertAlmostEqual(q["vdsq_v"], 0.0, places=4)
        self.assertFalse(q["valid"])
        self.assertIn("outside saturation model", q["message"])

    def test_chooses_physical_root_not_eight_ma(self):
        q = self_bias_qpoint(15.0, 2.0, 1.0, 8.0, -4.0)
        self.assertNotAlmostEqual(q["idq_ma"], 8.0, places=4)

    def test_check_region_boundary(self):
        is_sat, required = check_region(2.0, -2.0, -4.0)
        self.assertTrue(is_sat)
        self.assertAlmostEqual(required, 2.0, places=6)
        self.assertFalse(check_region(1.0, -2.0, -4.0)[0])

    def test_rs_zero_rejected(self):
        with self.assertRaises(ValueError):
            validate_circuit_params(15.0, 2.0, 0.0)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s tests -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'src.self_bias'`

- [ ] **Step 3: Implement in `src/self_bias.py`**

Bisection (algorithm — ใส่ตามนี้):
```python
def self_bias_qpoint(vdd_v, rd_kohm, rs_kohm, idss_ma, vp_v):
    validate_circuit_params(vdd_v, rd_kohm, rs_kohm)
    validate_jfet_params(idss_ma, vp_v)

    def g(vgs_v):  # residual: curve - load line
        return id_current(vgs_v, idss_ma, vp_v) + vgs_v / rs_kohm

    lo, hi = vp_v, 0.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if g(mid) > 0:
            hi = mid
        else:
            lo = mid
    vgsq_v = (lo + hi) / 2
    idq_ma = id_current(vgsq_v, idss_ma, vp_v)
    vdsq_v = vdd_v - idq_ma * (rd_kohm + rs_kohm)
    is_sat, required = check_region(vdsq_v, vgsq_v, vp_v)
    return {
        "idq_ma": idq_ma,
        "vgsq_v": vgsq_v,
        "vdsq_v": vdsq_v,
        "region": "Saturation" if is_sat else "WARNING",
        "valid": is_sat,
        "message": "" if is_sat else f"outside saturation model: VDS={vdsq_v:.3f} V < VGS-VP={required:.3f} V",
    }
```
- `check_region`: `required = vgs_v - vp_v`; คืน `(vds_v >= required - 1e-9, required)`
- `validate_circuit_params`: ถ้า `vdd_v <= 0` / `rd_kohm <= 0` / `rs_kohm <= 0` → raise `ValueError` พร้อมชื่อพารามิเตอร์ที่ผิด

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s tests -v`
Expected: PASS (16 tests)

- [ ] **Step 5: Commit**

```bash
git add src/self_bias.py tests/test_self_bias.py
git commit -m "feat: self-bias Q-point via bisection with saturation check"
```

---

### Task 4: CLI `main.py` (argparse + plot + results)

**Files:**
- Create: `src/main.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `transfer_curve`, `self_bias_qpoint`, `validate_jfet_params`, `validate_circuit_params`
- Produces:
  - `build_argparser() -> argparse.ArgumentParser`
  - `plot_transfer(curve, path: str, show: bool) -> None`
  - `run(argv=None) -> int` (0 = สำเร็จ, ไม่ใช่ 0 = error)

- [ ] **Step 1: Write the failing test**

```python
# tests/test_cli.py
import subprocess
import sys
import unittest


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "src.main", "--no-show", *args],
        capture_output=True, text=True,
    )


class TestCli(unittest.TestCase):
    def test_default_run_prints_qpoint(self):
        r = run_cli()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("IDQ", r.stdout)
        self.assertIn("Saturation", r.stdout)

    def test_low_vdd_warns(self):
        r = run_cli("--vdd", "6")
        self.assertIn("WARNING", r.stdout)

    def test_positive_vp_errors(self):
        r = run_cli("--vp", "4")
        self.assertNotEqual(r.returncode, 0)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s tests -v`
Expected: FAIL — `No module named src.main`

- [ ] **Step 3: Implement `src/main.py`**

- `build_argparser`: `--idss` (8.0), `--vp` (-4.0), `--vdd` (15.0), `--rd` (2.0), `--rs` (1.0), `--n-points` (101), `--out` (`outputs/transfer_curve.png`), `--no-show` (`store_true`)
- `plot_transfer`: ใช้ `matplotlib`; ถ้า `--no-show` ให้ `matplotlib.use("Agg")` ก่อน `pyplot`; `xlabel="VGS (V)"`, `ylabel="ID (mA)"`, `title="N-channel JFET Transfer Curve"`, `grid(True)`, สร้างโฟลเดอร์ปลายทางถ้าไม่มี, `savefig(path)`, ถ้า `show` ก็ `plt.show()`
- `run`: parse → `validate_jfet_params` + `validate_circuit_params` (จับ `ValueError` → พิมพ์ `Error: ...` ไป `stderr`, `return 2`) → `transfer_curve` → `plot_transfer` → `self_bias_qpoint` → พิมพ์ตารางสรุป:
  `IDQ = {idq_ma:.3f} mA`, `VGSQ = {vgsq_v:.3f} V`, `VDSQ = {vdsq_v:.3f} V`, `Region = {region}` และถ้า `not valid` พิมพ์ `WARNING: {message}`
- `if __name__ == "__main__": raise SystemExit(run())`

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s tests -v`
Expected: PASS (19 tests) — และมีไฟล์ `outputs/transfer_curve.png` ถูกสร้าง

- [ ] **Step 5: Commit**

```bash
git add src/main.py tests/test_cli.py outputs/transfer_curve.png
git commit -m "feat: CLI with argparse, transfer plot and Q-point output"
```

---

### Task 5: README + end-to-end verification (J1–J6)

**Files:**
- Create: `README.md`

**Interfaces:**
- Consumes: CLI จาก Task 4
- Produces: เอกสารวิธีติดตั้ง/รัน + ผลตัวอย่าง

- [ ] **Step 1: เขียน `README.md`**

ต้องมี: วิธีติดตั้ง (`python -m pip install matplotlib` ถ้ายังไม่มี), คำสั่งรัน, ตัวอย่าง Input/Output, คำอธิบายหน่วย (mA/kΩ/V) และคำเตือนว่าเป็น DC ideal model

- [ ] **Step 2: รัน end-to-end ตาม Acceptance Criteria**

Run ทีละคำสั่ง:
```bash
python -m src.main --no-show
python -m src.main --no-show --vdd 6
python -m src.main --no-show --vp 4
```
Expected:
- คำสั่งแรก: `IDQ = 2.000 mA`, `VGSQ = -2.000 V`, `VDSQ = 9.000 V`, `Region = Saturation`
- คำสั่งที่สอง: มี `WARNING` และ `valid` ไม่ผ่าน (VDSQ = 0.000 V)
- คำสั่งที่สาม: exit code ≠ 0 พร้อม `Error: VP must be negative`

- [ ] **Step 3: ตรวจ Transfer single-point (J1–J3)**

รัน `python -c "from src.jfet_model import id_current as f; print(f(0,8,-4), f(-4,8,-4), f(-2,8,-4))"`
Expected: `8.0 0.0 2.0`

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "docs: README with run instructions and sample output"
```

---

## Self-Review (done)

- **Spec coverage:** FR-01→Task 1/4, FR-02→Task 2, FR-03→Task 4, FR-04→Task 3, FR-05→Task 3, FR-06→Task 4; AC-01..03→Task 1, AC-04..05→Task 3, AC-06→Task 1/4
- **Type consistency:** ชื่อฟังก์ชัน/คีย์ dict ตรงกันทุก task (`idq_ma`, `vgsq_v`, `vdsq_v`, `region`, `valid`, `message`)
- **Review Focus:** ทุกข้อมี test ใน task ที่ระบุ (1→T3, 2→T1, 3→T3/T4, 4→T1/T2, 5→T1)
