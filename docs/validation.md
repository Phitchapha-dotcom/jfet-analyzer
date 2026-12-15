# validation.md — ตรวจผลลัพธ์กับสมการ (Lab 05 / Step 7)

- **Environment:** Python 3.12.7, matplotlib 3.11.0 (Windows)
- **ค่าฐาน:** `IDSS = 8 mA`, `VP = −4 V`
- **Tolerance:** ±0.01 (mA / V)
- **คำสั่งรัน:** `python -m src.main --no-show` (ค่า default = J4), `python -m unittest discover -s tests`

## ตารางผลการตรวจ (Input → Expected → Observed → PASS/FAIL)

| Case | Input / เงื่อนไข | Expected (คำนวณมือ) | Observed (โปรแกรม) | ผล |
|---|---|---|---|---|
| **J1** | `IDSS=8 mA, VP=−4 V, VGS=0 V` | `ID = 8.000 mA` (= IDSS) | `ID = 8.000 mA` | **PASS** |
| **J2** | `VGS = VP = −4 V` | `ID = 0.000 mA` (Cutoff) | `ID = 0.000 mA` | **PASS** |
| **J3** | `VGS = −2 V` | `ID = 2.000 mA` | `ID = 2.000 mA` | **PASS** |
| **J4** | `VDD=15 V, RD=2 kΩ, RS=1 kΩ, IDSS=8 mA, VP=−4 V` | `IDQ=2.000 mA, VGSQ=−2.000 V, VDSQ=9.000 V, Saturation` | `IDQ=2.000 mA, VGSQ=−2.000 V, VDSQ=9.000 V, Region=Saturation` | **PASS** |
| **J5** | เปลี่ยนเฉพาะ `VDD=6 V` จาก J4 | ต้องได้ `IDQ=2.000 mA, VGSQ=−2.000 V, VDSQ=0.000 V` และ **WARNING** (เพราะ `0 < VGS−VP = 2 V`) | `IDQ=2.000 mA, VGSQ=−2.000 V, VDSQ=0.000 V, Region=WARNING`, `WARNING: outside saturation model: VDS=0.000 V < VGS-VP=2.000 V` | **PASS** |
| **J6** | `VP = +4 V` (และ `VGS = +1 V`) | Error / out-of-model — ไม่คำนวณต่อ | `Error: VP must be negative for N-channel JFET (got 4.0 V)` exit=2; `ValueError: VGS > 0 is outside the N-channel JFET model (got 1.0 V)` | **PASS** |

> สรุป: ผ่านทั้ง 6 cases (J1–J6) — ผลจากโปรแกรมตรงกับที่คำนวณมือทุกค่า

---

## 1) ตัวอย่างการแทนค่า Transfer (J3: `VGS = −2 V`)

Shockley: `ID = IDSS (1 − VGS / VP)²`

```
ID = 8 mA × (1 − (−2 V)/(−4 V))²
   = 8 mA × (1 − 0.5)²
   = 8 mA × (0.5)²
   = 8 mA × 0.25
   = 2.000 mA
```

เทียบกับโปรแกรม: `J3 2.000` → **PASS**

## 2) ตัวอย่างการแทนค่า Self-Bias (J4)

`VDD = 15 V, RD = 2 kΩ, RS = 1 kΩ, IDSS = 8 mA, VP = −4 V`

จาก `VGS = −ID·RS = −ID·(1 kΩ)` (ID เป็น mA → VGS เป็น V) และ Shockley:
`ID = 8 (1 − VGS/(−4))² = 8 (1 + VGS/4)²`

แทน `VGS = −ID`:

```
ID = 8 (1 − ID/4)²
   = 8 (1 − ID/2 + ID²/16)
   = 8 − 4·ID + 0.5·ID²
→ 0.5·ID² − 5·ID + 8 = 0
→ ID² − 10·ID + 16 = 0
→ (ID − 2)(ID − 8) = 0
→ ID = 2 mA หรือ ID = 8 mA
```

ตรวจรากกับช่วงฟิสิกส์ `VP ≤ VGS ≤ 0`:
- `ID = 2 mA` → `VGS = −ID·RS = −2 V` → อยู่ใน `[−4, 0]` ✅ **Physical root**
- `ID = 8 mA` → `VGS = −8 V` → อยู่นอกช่วง (`< VP`) ❌ ใช้ไม่ได้

ดังนั้น **`IDQ = 2.000 mA`, `VGSQ = −2.000 V`**

```
VDSQ = VDD − IDQ · (RD + RS)
     = 15 V − 2 mA × (2 kΩ + 1 kΩ)
     = 15 − 2 × 3
     = 9.000 V
```

ตรวจ Saturation: `VGS − VP = (−2) − (−4) = 2.000 V`; `VDSQ = 9.000 V ≥ 2.000 V` → **Saturation** ✅

## 3) วิธีเลือกรากที่ถูกต้อง (Physical Root)

โปรแกรมไม่ได้เลือกรากจากสมการกำลังสองตรง ๆ แต่ใช้ **bisection** บน residual:

```
g(VGS) = ID(VGS) + VGS / RS      (หาค่า VGS ที่ Shockley = เส้นโหลด −VGS/RS)
```

ในช่วง `[VP, 0]`:
- `g(VP) = 0 + VP/RS < 0` (VP เป็นลบ, RS > 0)
- `g(0)  = IDSS + 0 > 0`
- `g` เพิ่มขึ้นตลอดช่วง → **มีรากเดียว** และรากนั้นอยู่ในช่วง `VP ≤ VGS ≤ 0` โดยอัตโนมัติ

รากที่สองจาก quadratic (J4: `ID = 8 mA → VGS = −8 V`) จึงถูกตัดออกโดยเงื่อนไขช่วงฟิสิกส์ ไม่ถูกนำมาใช้

## 4) กรณี Warning (J5: `VDD = 6 V`)

```
VDSQ = 6 − 2 × (2 + 1) = 0.000 V
VGS − VP = 2.000 V
VDS (0.000 V) < VGS − VP (2.000 V) → ไม่อยู่ใน Saturation
```

ผลจากโปรแกรม: แสดง `IDQ/VGSQ/VDSQ` ตามที่คำนวณได้ **พร้อมป้าย WARNING** ว่าไม่ใช่ Q-point ที่ใช้ได้ (ตรงกับแนวทาง (A) ที่อนุมัติใน Step 2)

## 5) หลักฐานการรัน test suite

```
python -m unittest discover -s tests
Ran 19 tests in 1.096s
OK
```
