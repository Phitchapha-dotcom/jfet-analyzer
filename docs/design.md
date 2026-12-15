# design.md — JFET Analyzer (N-channel JFET Transfer & Self-Bias)

---

## 1. Problem Statement

นักศึกษา Electrical Engineering ต้องคำนวณ Transfer Characteristic และ Q-point ของวงจร
Self-Bias (N-channel JFET) ด้วยมือ ซึ่งช้าและผิดพลาดง่าย โดยเฉพาะการตรวจว่าคำตอบยังอยู่ในย่าน
Saturation โปรแกรมนี้จึงรับพารามิเตอร์ของ JFET และวงจร แล้วสร้างกราฟ Transfer พร้อมหา Q-point
ที่ถูกต้องตามฟิสิกส์และตรวจช่วงการทำงานให้ 


## 2. Functional Requirements

| ID | Requirement | Input | Output |
|---|---|---|---|
| FR-01 | รับพารามิเตอร์ JFET ผ่าน CLI และ validate | `idss` (mA), `vp` (V) | ค่าที่ผ่านการตรวจ หรือ error message |
| FR-02 | สร้างชุดข้อมูล Transfer Curve | `idss`, `vp`, `n_points=101` | list ของ `(vgs, id)` ตั้งแต่ `VP → 0` |
| FR-03 | พล็อตกราฟ `ID` (mA) vs `VGS` (V) พร้อมหน่วยบนแกน | ข้อมูลจาก FR-02 | แสดงกราฟ + บันทึก `outputs/transfer_curve.png` |
| FR-04 | หา Self-Bias Q-point | `vdd` (V), `rd` (kΩ), `rs` (kΩ), `idss`, `vp` | `IDQ` (mA), `VGSQ` (V), `VDSQ` (V) |
| FR-05 | ตรวจ Operating Region (Saturation) | ผลจาก FR-04 | `status` = Saturation / WARNING |
| FR-06 | แสดงผลลัพธ์แบบมีหน่วยชัดเจน | ผลจาก FR-02/04/05 | ตาราง/ข้อความบน stdout + PNG |

## 3. Non-functional Requirements

| ID | Requirement |
|---|---|
| NFR-01 | หน่วยชัดเจนและสอดคล้องทั้งระบบ: กระแส **mA**, ความต้านทาน **kΩ**, แรงดัน **V** (`mA × kΩ = V`) |
| NFR-02 | **ไม่รายงานผลสำเร็จเมื่อ Input ผิด** — ค่าที่ไม่สมเหตุสมผลต้องถูกปฏิเสธพร้อมข้อความบอกค่าที่ผิด |
| NFR-03 | โมเดลต้องไม่ถูกใช้เกินขอบเขต — ถ้า `VDS < VGS − VP` ต้องขึ้น `WARNING` ไม่ใช่รายงานเป็น Q-point ที่ใช้ได้ |
| NFR-04 | รันซ้ำได้ (reproducible): คำสั่งเดียว + ค่า default ทำให้ได้ผลเดิม (สำหรับ README / ตรวจย้อนหลัง) |

## 4. Acceptance Criteria

| ID | Input | Expected Behavior |
|---|---|---|
| AC-01 (J1) | `idss=8, vp=−4, vgs=0` | `ID = 8.000 mA` (= `IDSS`) |
| AC-02 (J2) | `vgs = vp = −4 V` | `ID = 0.000 mA` (Cutoff) |
| AC-03 (J3) | `vgs = −2 V` | `ID = 2.000 mA` |
| AC-04 (J4) | `vdd=15, rd=2, rs=1, idss=8, vp=−4` | `IDQ=2.000 mA, VGSQ=−2.000 V, VDSQ=9.000 V`, status = **Saturation** (`9 ≥ 2`) |
| AC-05 (J5) | `vdd=6` (อื่นเดิม) | ได้ `IDQ=2.000 mA, VGSQ=−2.000 V` แต่ `VDSQ=0.000 V < 2.000 V` → **WARNING (Model not applicable)** |
| AC-06 (J6) | `vp=+4` หรือ `vgs>0` | **Error / out-of-model** — ไม่ให้ Q-point / ไม่คำนวณต่อ |

> Tolerance ตรวจผล: `±0.01` ในหน่วยของค่าที่เทียบ (mA / V)

## 5. Out-of-Scope
ยังไม่ต้องทำ AC analysis, MOSFET, Web UI และ SPICE
## 6. Input / Output Contract

**หน่วย:** mA / kΩ / V ตลอดระบบ — ไม่แปลงเป็น SI ภายใน

| ชื่อ | หน่วย | ช่วง/เงื่อนไขที่ใช้ได้ | ถ้าผิด |
|---|---|---|---|
| `idss` | mA | `> 0` | Error |
| `vp` | V | `< 0` (N-channel) | Error `"VP must be negative"` |
| `vgs` | V | `vp ≤ vgs ≤ 0` | `< vp` → Cutoff (ID=0); `> 0` → out-of-model |
| `vdd` | V | `> 0` | Error |
| `rd` | kΩ | `> 0` | Error |
| `rs` | kΩ | `> 0` | Error |

**Output ที่ต้องมี**
- `transfer`: list ของ `(vgs_V, id_mA)` จำนวน 101 จุด
- `qpoint`: `idq_ma`, `vgsq_v`, `vdsq_v`, `region`, `valid` (bool), `message`
- `fig`: `outputs/transfer_curve.png`

**กรณีให้คำตอบไม่ได้อย่างน่าเชื่อถือ:** `valid=False` + `message` (เช่น `"outside saturation model"`) — ยังคงแสดงค่าที่คำนวณได้เพื่อการวิเคราะห์ แต่ติดป้ายว่าไม่ใช่ Q-point ที่ใช้ได้

---

## 7. Architecture / Data Flow

```mermaid
flowchart LR
    IN["Input<br/>idss, vp, vdd, rd, rs<br/>(mA, V, kΩ)"]
    VAL["Validation<br/>VP&lt;0 · IDSS&gt;0 · VDD/RD/RS&gt;0<br/>(invalid → error, หยุด)"]
    TM["Transfer Model<br/>ID = IDSS(1 − VGS/VP)²<br/>sweep VP→0 (101 จุด)"]
    SB["Self-Bias Solver<br/>VGS = −ID·RS ∩ Shockley (bisection)<br/>→ IDQ, VGSQ, VDSQ"]
    PLOT["Plot<br/>ID (mA) vs VGS (V)<br/>outputs/transfer_curve.png"]
    WARN["Warning<br/>VDS &lt; VGS − VP<br/>model not applicable"]

    IN --> VAL
    VAL -->|valid| TM
    VAL -->|valid| SB
    TM --> PLOT
    SB -->|VDS &lt; VGS−VP| WARN
```

**หน้าที่ของแต่ละโมดูล (ตาม Diagram)**

| โมดูล | หน้าที่ | ไฟล์ / ฟังก์ชัน |
|---|---|---|
| **Input** | รับ `idss, vp, vdd, rd, rs` จาก command line พร้อมหน่วย (mA, V, kΩ) | `main.build_argparser()` |
| **Validation** | ตรวจ `VP<0`, `IDSS>0`, `VDD/RD/RS>0`; ถ้าผิด → หยุดพร้อม error ไม่คำนวณต่อ | `jfet_model.validate_jfet_params()`, `self_bias.validate_circuit_params()` |
| **Transfer Model** | คำนวณ `ID` ด้วย Shockley แล้วสร้าง curve จาก `VP→0` จำนวน 101 จุด | `jfet_model.id_current()`, `transfer_curve()` |
| **Self-Bias Solver** | แก้ `VGS = −ID·RS` ตัดกับ Shockley ด้วย bisection → `IDQ, VGSQ, VDSQ` | `self_bias.self_bias_qpoint()` |
| **Plot** | พล็อต `ID (mA)` vs `VGS (V)` พร้อมหน่วยบนแกน และบันทึก `outputs/transfer_curve.png` | `main.plot_transfer()` |
| **Warning** | ตรวจ `VDS < VGS − VP` → `valid=False` + message (ไม่รายงานเป็น Q-point ที่ใช้ได้) | `self_bias.check_region()` |

```mermaid
flowchart TB
    subgraph src
        M["jfet_model.py<br/>• id()<br/>• transfer_curve()"]
        S["self_bias.py<br/>• self_bias_qpoint()<br/>• check_region()"]
        A["main.py<br/>• build_argparser()<br/>• run()<br/>• plot_transfer()"]
    end
    A --> M
    A --> S
    M --> A
    S --> A
```

**Module boundaries & function contracts (units ชัดเจนในชื่อ)**

| Function | รับ | คืน | หน่วย |
|---|---|---|---|
| `id_current(vgs_v, idss_ma, vp_v)` | `vgs, idss, vp` | `id_ma` (Cutoff→0, out-of-model→raise) | mA |
| `transfer_curve(idss_ma, vp_v, n_points=101)` | `idss, vp, n` | `[(vgs_v, id_ma), ...]` | V, mA |
| `self_bias_qpoint(vdd_v, rd_kohm, rs_kohm, idss_ma, vp_v)` | วงจร + JFET | `{idq_ma, vgsq_v, vdsq_v, region, valid, message}` | mA, V |
| `check_region(vds_v, vgs_v, vp_v)` | `vds, vgs, vp` | `(is_saturation, required_min)` | V |
| `main.run(args)` | argparse args | orchestrate + print + save PNG | — |

**Self-Bias solving method:** เนื่องจาก `IDSS, VP, RS` กำหนดจุดตัดเพียงจุดเดียวในช่วง `VP..0`
(เส้นโค้งเพิ่มขึ้น–เส้นโหลดลดลง) จึงใช้ **bisection บน residual `g(VGS) = ID(VGS) + VGS/RS`**
ในช่วง `[VP, 0]` — รากจึงอยู่ในย่านฟิสิกส์โดยอัตโนมัติ และอธิบายได้ (ตรงกับใบงาน Step 6)

---

## 8. Design Decision

**Design reviewed and approved by me**

**เหตุผลที่เลือกโครงสร้างนี้**
1. **แยกความรับผิดชอบชัด** — `jfet_model.py` (สมการ Transfer) / `self_bias.py` (Q-point + ตรวจ region) / `main.py` (CLI + orchestrate + plot) ทำให้แต่ละส่วนทดสอบและอธิบายได้แยกกัน
2. **ฟังก์ชันเล็ก หน่วยฝังในชื่อ** (`_ma`, `_v`, `_kohm`) — ลดความผิดพลาดเรื่องหน่วย (`mA × kΩ = V`) ตรงกับ NFR-01
3. **`main.py` ไม่มี business logic** — เปลี่ยนวิธีนำเสนอ (CLI → notebook) ได้โดยไม่แตะสมการ
4. **bisection เลือกรากในช่วง `[VP, 0]` โดยธรรมชาติ** — ไม่ต้องเลือกราก quadratic และตรงกับใบงาน Step 6
5. **`argparse` คำสั่งเดียวรันทั้ง Transfer + Q-point** — ทำซ้ำ/ทดสอบง่าย ตรงกับ NFR-04

> หมายเหตุ: ใช้ Mermaid วาด diagram เพราะ `diagram-design` skill ไม่พร้อมใน environment นี้ 
