# FET Bias & Q-Point Analyzer — Lab 06 (+ Lab 05 CLI)

เว็บแอปพลิเคชันสำหรับวิเคราะห์ **DC Bias & Q-Point** ของ N-channel FET
(JFET, d-MOSFET, e-MOSFET) ครบทั้ง **9 กรณี EE01–EE09** ตาม Lab 06
พร้อมกราฟ Transfer Characteristic + Bias Line, กราฟ DC Drain Load Line,
วงจร Schematic ตามอุปกรณ์/วิธี Bias, สมการและวิธีทำแบบแทนค่า และการแจ้งเตือน
Cutoff / Warning / Model Limit

ต่อยอดจาก Repository เดิมของ Lab 05 (N-channel JFET Self-Bias CLI) โดยยังคงไฟล์และ
คำสั่งของ Lab 05 ไว้ใช้งานได้ตามเดิม

## Repository URL

```text
https://github.com/Phitchapha-dotcom/jfet-analyzer.git
```

Clone และเข้าโฟลเดอร์โปรเจกต์:

```bash
git clone https://github.com/Phitchapha-dotcom/jfet-analyzer.git
cd jfet-analyzer
```

## Lab 06 Web App

### Requirements

- Python 3.10+ (ทดสอบกับ Python 3.12.7)
- Web UI ใช้ Python standard library + HTML/CSS/JavaScript ล้วน ไม่ต้องติดตั้ง framework หรือ dependency เพิ่ม
- `matplotlib` จำเป็นเฉพาะกับ Lab 05 CLI (`python -m src.main`) สำหรับบันทึกกราฟ PNG

### วิธีรัน Web App

```bash
python -m src.webapp
```

จากนั้นเปิด URL ที่โปรแกรมพิมพ์ เช่น `http://localhost:8000/` (ค่า default จะเปิด browser ให้อัตโนมัติ)

ตัวเลือก:

| Flag | Default | ความหมาย |
|---|---|---|
| `--host` | `127.0.0.1` | bind address |
| `--port` | `8000` | port ของเว็บเซิร์ฟเวอร์ |
| `--no-open` | ปิด | ไม่เปิด browser อัตโนมัติ |
| `--verbose` | ปิด | แสดง HTTP request log |

### ความสามารถหลัก

- **EE01–EE09 presets** ครบ 9 Device–Bias combinations: N-channel JFET (Fixed, Self, Divider),
  d-MOSFET (Fixed, Self, Divider), e-MOSFET (Fixed, Divider, Drain-to-Gate Feedback)
  เลือกเคสจากปุ่ม EE01–EE09 หรือเลือก FET family / Bias method ก็ได้
- **แก้ค่าแบบ live + ปุ่ม Calculate Q-point** — เปลี่ยน VDD, RD, RS, RG, R1, R2, VG, IDSS, VP, VT, K
  แล้วคำนวณ Q-point ใหม่ทันที (debounce 90 ms + ป้องกัน response เก่าทับผลใหม่)
  และสามารถกดปุ่ม **Calculate Q-point** หรือกด Enter ในช่องกรอกเพื่อ submit ค่าปัจจุบันและคำนวณทันที
- **ผลลัพธ์** — `IDQ` (mA), `VGSQ` (V), `VDSQ` (V), node voltages `VG`, `VS`, `VD`,
  Device & Bias, Operating Status/Warning
- **กราฟ 2 แบบ (SVG)** — Transfer Characteristic + Bias Line (`VGS–ID`) และ
  DC Drain Load Line (`VDS–ID`) พร้อม marker Q-point ที่ตรงกับค่าคำนวณ
- **Schematic** — วาดวงจรตาม Device (JFET / d-MOSFET / e-MOSFET) และ Bias method
  แสดงค่า RD, RS, RG, R1, R2, VDD, VG
- **สถานะวิศวกรรม**
  - `SATURATION` — ผ่านเงื่อนไข `VDS ≥ VGS − VP` (JFET/d-MOSFET) หรือ `VDS ≥ VGS − VT` (e-MOSFET)
    และ `verified = true`
  - `CUTOFF` — `VGS ≤ VP` หรือ `VGS ≤ VT` → `IDQ = 0 mA` (ไม่ยืนยันว่าเป็น conducting Q-point)
  - `WARNING` — คำนวณได้แต่ `VDS` ต่ำกว่าเงื่อนไข Saturation → แสดงค่าแต่ติดป้ายว่าไม่ใช่ Q-point ที่ยืนยันได้
  - `MODEL_LIMIT` — ไม่มี Q-point ในขอบเขตแบบจำลอง เช่น JFET ได้ `VGS > 0` → ไม่แสดงตัวเลข Q-point
  - Input ผิด (ค่าว่าง, ไม่ใช่ตัวเลข, `VP ≥ 0`, ค่าติดลบที่ไม่ควรเป็น, `RS ≠ 0` กับ Fixed/Feedback)
    → error banner และล้างผลลัพธ์เดิม
- **RG เป็นอุดมคติ** (`IG ≈ 0`) — ไม่มีผลต่อ Q-point และแสดงหมายเหตุไว้ใน UI/สมการ
- **หน่วยสม่ำเสมอ** — V, mA, kΩ, K ใน mA/V² (`mA × kΩ = V`) และแรงดันทุกจุดอ้างอิง ground (0 V)

### ตาราง EE01–EE09 (ค่าตาม Preset)

| Case | Device | Bias | Preset (V, mA, kΩ) | IDQ (mA) | VGSQ (V) | VDSQ (V) |
|---|---|---|---|---|---|---|
| EE01 | JFET | Fixed | VDD=15, RD=1, RG=1000, VG=−1, IDSS=8, VP=−4 | 4.500 | −1.000 | 10.500 |
| EE02 | JFET | Self | VDD=15, RD=2, RS=1, RG=1000, IDSS=8, VP=−4 | 2.000 | −2.000 | 9.000 |
| EE03 | JFET | Divider | VDD=15, RD=1, RS=1, R1=400, R2=100, IDSS=8, VP=−4 | 4.127 | −1.127 | 6.746 |
| EE04 | d-MOSFET | Fixed | VDD=15, RD=0.5, RG=1000, VG=1, IDSS=8, VP=−4 | 12.500 | 1.000 | 8.750 |
| EE05 | d-MOSFET | Self | same as EE02 | 2.000 | −2.000 | 9.000 |
| EE06 | d-MOSFET | Divider | VDD=15, RD=0.5, RS=0.2, R1=400, R2=100, IDSS=8, VP=−4 | 11.266 | 0.747 | 7.114 |
| EE07 | e-MOSFET | Fixed | VDD=15, RD=2, RG=1000, VG=4, VT=2, K=1 | 4.000 | 4.000 | 7.000 |
| EE08 | e-MOSFET | Divider | VDD=15, RD=2, RS=0.5, R1=200, R2=100, VT=2, K=0.5 | 2.000 | 4.000 | 10.000 |
| EE09 | e-MOSFET | Feedback | VDD=12, RD=2, RG=1000, VT=2, K=1 | 4.000 | 4.000 | 4.000 |

### สมการที่ใช้

- **JFET / d-MOSFET (Shockley):** `ID = IDSS (1 − VGS/VP)²`
  - `VP = VGS(off) < 0`; JFET ใช้ได้เฉพาะ `VP ≤ VGS ≤ 0` (VGS > 0 อยู่นอกแบบจำลอง)
  - d-MOSFET ใช้ได้ถึง `VGS > 0` (enhancement mode) และ `VGS = 0`; Cutoff เมื่อ `VGS ≤ VP`
- **e-MOSFET (Threshold square-law):** `ID = K (VGS − VT)²` เมื่อ `VGS > VT`; Cutoff เมื่อ `VGS ≤ VT`
- **Bias relations**
  - Fixed: `VGS = VG` (source grounded)
  - Self: `VGS = −ID·RS` (`VG = 0` ผ่าน RG)
  - Divider: `VG = VDD·R2/(R1+R2)`, `VGS = VG − ID·RS`
  - Feedback: `VG = VD` (IG ≈ 0), `VGS = VD = VDD − ID·RD` (source grounded)
- **Node voltages / region check**
  - `VS = IDQ·RS`, `VD = VDD − IDQ·RD`, `VDS = VD − VS`
  - JFET/d-MOSFET: `VDS ≥ VGS − VP`; e-MOSFET: `VDS ≥ VGS − VT`
- **Solver:** bisection บน residual ในช่วงฟิสิกส์ (เช่น Self-Bias หา root ใน `[VP, 0]`
  จึงเลือกราก `ID=2 mA` ของ EE02 และตัดราก `8 mA` ที่ให้ `VGS=−8 V < VP` ทิ้ง)

### HTTP API (สำหรับตรวจสอบ/ต่อยอด)

| Method & Path | รายละเอียด |
|---|---|
| `GET /` | หน้าเว็บ `web/index.html` |
| `GET /api/cases` | รายการ preset EE01–EE09 + metadata ของ device/bias |
| `GET /api/health` | health check |
| `POST /api/analyze` | body `{"device":"jfet","bias":"self","params":{...}}` → ผลวิเคราะห์ JSON (HTTP 400 เมื่อ input ผิด) |

## Run Tests

```bash
python -m unittest discover -s tests
```

ครอบคลุม Lab 05 เดิม 19 tests + Lab 06 tests สำหรับ EE01–EE09, สถานะ Cutoff/Warning/Model Limit,
การเลือกรากฟิสิกส์, ความสอดคล้องของกราฟ, sensitivity, validation และ HTTP API/static routes
(คาดหวัง `Ran 83 tests ... OK`)

ตรวจ syntax ของ JavaScript (ถ้ามี Node.js):

```bash
node --check web/app.js
node --check web/charts.js
node --check web/schematic.js
```

## Project Structure

```
jfet-analyzer/
├── README.md
├── src/
│   ├── fet_engine.py    # Lab 06: validation, EE01–EE09 solvers, steps, graph payloads
│   ├── webapp.py        # Lab 06: stdlib HTTP server + JSON API + static routes
│   ├── jfet_model.py    # Lab 05: Shockley model + transfer curve
│   ├── self_bias.py     # Lab 05: self-bias Q-point + region check
│   └── main.py          # Lab 05: CLI (argparse) + matplotlib plot
├── web/
│   ├── index.html       # Lab 06 UI shell
│   ├── styles.css       # responsive engineering-style UI
│   ├── app.js           # state, live API calls, results/equation rendering
│   ├── charts.js        # SVG transfer/bias-line and load-line charts
│   ├── schematic.js     # device-aware, bias-aware SVG schematic
│   └── favicon.svg
├── tests/
│   ├── test_fet_engine.py   # Lab 06 engine tests (EE01–EE09 + edge cases)
│   ├── test_webapp.py       # Lab 06 HTTP API/static/error tests
│   ├── test_jfet_model.py   # Lab 05
│   ├── test_self_bias.py    # Lab 05
│   └── test_cli.py          # Lab 05
├── docs/
│   ├── lab06-design.md      # Lab 06 design + ER-01–ER-06 traceability (sections 01–09)
│   ├── lab06-validation.md  # coverage, hand calculations, graphs, sensitivity, model limits
│   ├── evidence/
│   │   ├── lab06-ee02.png                         # full-page UI screenshot (default EE02 view)
│   │   ├── lab06-evidence-jfet-ee02.png           # equation evidence: JFET EE02
│   │   ├── lab06-evidence-dmosfet-ee04.png        # equation evidence: d-MOSFET EE04
│   │   ├── lab06-evidence-emosfet-ee07.png        # equation evidence: e-MOSFET EE07
│   │   ├── lab06-evidence-warning-ee02-vdd6.png   # WARNING case: EE02 VDD=6 V
│   │   └── lab06-evidence-cutoff-ee07-vg1p5.png   # CUTOFF case: EE07 VG=1.5 V
│   ├── ideas.md             # Lab 05 before AI + AI review
│   ├── design.md            # Lab 05 requirements / data flow
│   └── validation.md        # Lab 05 J1–J6 validation
└── outputs/
    └── transfer_curve.png   # Lab 05 CLI plot output (if generated)
```

## Lab 05 CLI (ยังใช้งานได้เหมือนเดิม)

```bash
python -m src.main              # เปิดหน้าต่างกราฟ + บันทึก PNG (default = เคส J4)
python -m src.main --no-show    # บันทึก PNG อย่างเดียว
python -m src.main --no-show --vdd 6   # ตัวอย่าง Warning
```

ดูรายละเอียด flag และตัวอย่าง output เดิมได้จาก [`docs/design.md`](docs/design.md),
[`docs/validation.md`](docs/validation.md) และ [`docs/ideas.md`](docs/ideas.md)

## Docs (Lab 06)

- [`docs/lab06-design.md`](docs/lab06-design.md) — ออกแบบระบบตามหัวข้อ 01–09 ของใบงาน,
  ตาราง EE01–EE09, สมการ/วิธีแก้สมการ, สถานะ, สถาปัตยกรรม, UI/API และ ER traceability
- [`docs/lab06-validation.md`](docs/lab06-validation.md) — หลักฐานตรวจสอบ: Coverage, Equation
  Consistency (คำนวณมือเทียบโปรแกรม), Graphical Q-point, Sensitivity, Model Limits และคำสั่งรัน

## Scope & Limitations

- เป็นแบบจำลอง DC แบบอุดมคติเพื่อการสอน: ไม่มี AC analysis, transient, อุณหภูมิ,
  channel-length modulation หรือ SPICE-level effects
- คำนวณเฉพาะ Saturation model; ถ้า `VDS` ต่ำกว่าเงื่อนไขจะรายงาน `WARNING` โดยไม่แก้สมการโหมด Triode
- JFET จำกัดช่วง `VP ≤ VGS ≤ 0` (ไม่รองรับ forward-biased gate)
- RG เป็นอุดมคติ (`IG = 0`) จึงไม่มีผลต่อ Q-point
