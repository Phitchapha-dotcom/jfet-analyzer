# JFET Analyzer — N-channel JFET Transfer & Self-Bias (Lab 05)

โปรแกรม Python (CLI) สำหรับคำนวณ **Transfer Characteristic** ตามแบบจำลอง Shockley และ
**DC Self-Bias Q-point** ของ N-channel JFET พร้อมพล็อตกราฟ `ID (mA)` vs `VGS (V)`
และแสดง `WARNING` เมื่อเงื่อนไข Saturation ของแบบจำลองไม่ผ่าน

## Requirements

- Python 3.10+ (ทดสอบกับ Python 3.12.7)
- `matplotlib` (สำหรับสร้างกราฟ)

ติดตั้ง dependency:

```bash
python -m pip install matplotlib
```

## Project Structure

```
jfet-analyzer/
├── README.md
├── src/
│   ├── jfet_model.py    # id_current(), transfer_curve(), validate_jfet_params()
│   ├── self_bias.py     # self_bias_qpoint(), check_region(), validate_circuit_params()
│   └── main.py          # CLI (argparse) + plot_transfer() + run()
├── tests/
│   ├── test_jfet_model.py
│   ├── test_self_bias.py
│   └── test_cli.py
├── docs/
│   ├── ideas.md         # Before AI + AI Review
│   ├── design.md        # requirements, acceptance criteria, data flow
│   └── validation.md    # ผลตรวจ J1–J6 กับสมการอ้างอิง
└── outputs/
    └── transfer_curve.png
```

## วิธีรันโปรแกรม

```bash
python -m src.main              # เปิดหน้าต่างกราฟ + บันทึก PNG (ค่า default = เคส J4)
python -m src.main --no-show    # บันทึก PNG อย่างเดียว (ไม่เปิดหน้าต่าง)
```

ตัวเลือก (options) — หน่วยทั้งระบบเป็น **mA / kΩ / V** (`mA × kΩ = V`):

| Flag | Default | หน่วย | ความหมาย |
|---|---|---|---|
| `--idss` | `8` | mA | กระแสอิ่มตัว `IDSS` |
| `--vp` | `-4` | V | Pinch-off voltage `VP` (ต้องเป็นค่าลบ) |
| `--vdd` | `15` | V | แรงดันแหล่งจ่าย `VDD` |
| `--rd` | `2` | kΩ | Drain resistor `RD` |
| `--rs` | `1` | kΩ | Source resistor `RS` |
| `--n-points` | `101` | — | จำนวนจุดของ Transfer Curve (`VP → 0`) |
| `--out` | `outputs/transfer_curve.png` | — | ไฟล์กราฟที่จะบันทึก |
| `--no-show` | ปิด | — | ไม่เปิดหน้าต่างกราฟ |

## ตัวอย่าง Input / Output

**ค่า default (เคส J4):**

```bash
python -m src.main --no-show
```

```text
IDSS = 8.000 mA, VP = -4.000 V
VDD = 15.000 V, RD = 2.000 kOhm, RS = 1.000 kOhm
Transfer curve: 101 points, VGS from -4.000 V to 0.000 V
ID at VGS=VP : 0.000 mA (cutoff)
ID at VGS=0  : 8.000 mA (IDSS)
Saved plot   : outputs\transfer_curve.png
--- Self-Bias Q-point ---
IDQ    = 2.000 mA
VGSQ   = -2.000 V
VDSQ   = 9.000 V
Region = Saturation
```

**กรณี Warning (เคส J5, `VDD = 6 V`):**

```bash
python -m src.main --no-show --vdd 6
```

```text
...
--- Self-Bias Q-point ---
IDQ    = 2.000 mA
VGSQ   = -2.000 V
VDSQ   = 0.000 V
Region = WARNING
WARNING: outside saturation model: VDS=0.000 V < VGS-VP=2.000 V
```

**กรณี Input ผิด (เคส J6, `VP = +4`):**

```bash
python -m src.main --no-show --vp 4
```

```text
Error: VP must be negative for N-channel JFET (got 4.0 V)
```

(exit code = 2, ไม่คำนวณต่อ)

**ตัวอย่างการเปลี่ยน Input:** `python -m src.main --no-show --idss 4`
จะได้กราฟที่ปลายสุด `ID = 4.000 mA` (IDSS ใหม่) และบันทึกทับ/ตาม `--out`

## หน่วยและสมการที่ใช้

- หน่วยทั้งระบบ: กระแส **mA**, ความต้านทาน **kΩ**, แรงดัน **V** (`mA × kΩ = V`)
- Shockley: `ID = IDSS (1 − VGS/VP)²` ใช้ในช่วง `VP ≤ VGS ≤ 0`
  - `VGS ≤ VP` → Cutoff (`ID = 0`)
  - `VGS > 0` → นอกขอบเขตแบบจำลอง (ValueError)
- Self-Bias: `VGS = −ID·RS`, `VDS = VDD − ID·(RD + RS)`
- Saturation check: `VDS ≥ VGS − VP` → ถ้าไม่ผ่านจะได้ `valid=False` + `WARNING` (ยังแสดงค่าที่คำนวณได้เพื่อวิเคราะห์ แต่ติดป้ายว่าไม่ใช่ Q-point ที่ใช้ได้)
- หา Q-point ด้วย **bisection** บน `g(VGS) = ID(VGS) + VGS/RS` ในช่วง `[VP, 0]` — มีรากเดียวในช่วงฟิสิกส์

## Run Tests

```bash
python -m unittest discover -s tests
```

ผลที่คาดหวัง: `Ran 19 tests ... OK`

## Docs

- [`docs/ideas.md`](docs/ideas.md) — แนวคิดก่อนใช้ AI + AI Review
- [`docs/design.md`](docs/design.md) — Requirements, Acceptance Criteria, Data Flow Diagram
- [`docs/validation.md`](docs/validation.md) — ตารางตรวจผล J1–J6 กับสมการอ้างอิง

## Scope & Limitations

เป็นแบบจำลอง DC แบบอุดมคติสำหรับการสอน: N-channel JFET ชนิดเดียว, Shockley model,
ไม่รองรับ AC analysis, MOSFET, Web UI หรือ SPICE
