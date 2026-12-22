"""DC bias and Q-point analysis for N-channel FETs (Lab 06).

Supported device families
    jfet      N-channel JFET          ID = IDSS (1 - VGS/VP)^2, VP <= VGS <= 0
    dmosfet   N-channel d-MOSFET      ID = IDSS (1 - VGS/VP)^2, VGS >= VP
    emosfet   N-channel e-MOSFET      ID = K (VGS - VT)^2 for VGS > VT

Supported bias methods (9 required EE01-EE09 combinations)
    fixed     Fixed Bias              VGS = VG (source grounded)
    self      Self-Bias               VGS = -ID*RS (gate at 0 V through RG)
    divider   Voltage-Divider Bias    VG = VDD*R2/(R1+R2), VGS = VG - ID*RS
    feedback  Drain-to-Gate Feedback  VGS = VD = VDD - ID*RD (source grounded)

Units: current mA, resistance kOhm, voltage V (mA * kOhm = V),
transconductance parameter K in mA/V^2.
All node voltages are referenced to circuit ground (0 V).
"""

from __future__ import annotations

import copy
import math

TOL = 1e-9

DEVICES = {
    "jfet": {
        "label": "N-channel JFET",
        "short": "JFET",
        "model": "Shockley transfer model",
        "equation": "ID = IDSS (1 - VGS/VP)^2",
        "cutoff_symbol": "VP",
        "region_symbol": "VP",
    },
    "dmosfet": {
        "label": "N-channel d-MOSFET",
        "short": "d-MOSFET",
        "model": "Shockley transfer model (depletion/enhancement)",
        "equation": "ID = IDSS (1 - VGS/VP)^2",
        "cutoff_symbol": "VP",
        "region_symbol": "VP",
    },
    "emosfet": {
        "label": "N-channel e-MOSFET",
        "short": "e-MOSFET",
        "model": "Threshold square-law model",
        "equation": "ID = K (VGS - VT)^2",
        "cutoff_symbol": "VT",
        "region_symbol": "VT",
    },
}

BIASES = {
    "fixed": {
        "label": "Fixed Bias",
        "equation": "VGS = VG (source grounded, RS = 0)",
    },
    "self": {
        "label": "Self-Bias",
        "equation": "VG = 0 via RG; VGS = -ID*RS",
    },
    "divider": {
        "label": "Voltage-Divider Bias",
        "equation": "VG = VDD*R2/(R1+R2); VGS = VG - ID*RS",
    },
    "feedback": {
        "label": "Drain-to-Gate Feedback Bias",
        "equation": "IG = 0 => VG = VD; VGS = VD = VDD - ID*RD (source grounded)",
    },
}

# Device/bias pairs required by the lab (EE01-EE09).
SUPPORTED = {
    ("jfet", "fixed"): "EE01",
    ("jfet", "self"): "EE02",
    ("jfet", "divider"): "EE03",
    ("dmosfet", "fixed"): "EE04",
    ("dmosfet", "self"): "EE05",
    ("dmosfet", "divider"): "EE06",
    ("emosfet", "fixed"): "EE07",
    ("emosfet", "divider"): "EE08",
    ("emosfet", "feedback"): "EE09",
}

CASES = {
    "EE01": {
        "device": "jfet",
        "bias": "fixed",
        "title": "JFET - Fixed Bias",
        "description": "Gate bias fixes VGS = VG; RG carries no DC current (IG = 0).",
        "params": {
            "vdd": 15.0, "rd": 1.0, "rs": 0.0, "rg": 1000.0, "vg": -1.0,
            "idss": 8.0, "vp": -4.0,
        },
    },
    "EE02": {
        "device": "jfet",
        "bias": "self",
        "title": "JFET - Self-Bias",
        "description": "Classic Shockley curve crossing the self-bias line VGS = -ID*RS.",
        "params": {
            "vdd": 15.0, "rd": 2.0, "rs": 1.0, "rg": 1000.0,
            "idss": 8.0, "vp": -4.0,
        },
    },
    "EE03": {
        "device": "jfet",
        "bias": "divider",
        "title": "JFET - Voltage-Divider Bias",
        "description": "Divider sets VG; source resistor drops VG - VGS. Selects the physical root.",
        "params": {
            "vdd": 15.0, "rd": 1.0, "rs": 1.0, "r1": 400.0, "r2": 100.0,
            "idss": 8.0, "vp": -4.0,
        },
    },
    "EE04": {
        "device": "dmosfet",
        "bias": "fixed",
        "title": "d-MOSFET - Fixed Bias (VGS > 0)",
        "description": "Depletion MOSFET operates in enhancement mode with positive VGS under Shockley model.",
        "params": {
            "vdd": 15.0, "rd": 0.5, "rs": 0.0, "rg": 1000.0, "vg": 1.0,
            "idss": 8.0, "vp": -4.0,
        },
    },
    "EE05": {
        "device": "dmosfet",
        "bias": "self",
        "title": "d-MOSFET - Self-Bias",
        "description": "Uses EE02 values: d-MOSFET in depletion mode (VGS < 0) follows the same Shockley self-bias relation.",
        "params": {
            "vdd": 15.0, "rd": 2.0, "rs": 1.0, "rg": 1000.0,
            "idss": 8.0, "vp": -4.0,
        },
    },
    "EE06": {
        "device": "dmosfet",
        "bias": "divider",
        "title": "d-MOSFET - Voltage-Divider Bias",
        "description": "Divider and RS set a positive VGS; d-MOSFET enhancement region under Shockley model.",
        "params": {
            "vdd": 15.0, "rd": 0.5, "rs": 0.2, "r1": 400.0, "r2": 100.0,
            "idss": 8.0, "vp": -4.0,
        },
    },
    "EE07": {
        "device": "emosfet",
        "bias": "fixed",
        "title": "e-MOSFET - Fixed Bias",
        "description": "Threshold square-law: VG must exceed VT; lowering VG below VT gives cutoff.",
        "params": {
            "vdd": 15.0, "rd": 2.0, "rs": 0.0, "rg": 1000.0, "vg": 4.0,
            "vt": 2.0, "k": 1.0,
        },
    },
    "EE08": {
        "device": "emosfet",
        "bias": "divider",
        "title": "e-MOSFET - Voltage-Divider Bias",
        "description": "Divider VG and source resistor set VGS above VT; chooses the physical root.",
        "params": {
            "vdd": 15.0, "rd": 2.0, "rs": 0.5, "r1": 200.0, "r2": 100.0,
            "vt": 2.0, "k": 0.5,
        },
    },
    "EE09": {
        "device": "emosfet",
        "bias": "feedback",
        "title": "e-MOSFET - Drain-to-Gate Feedback",
        "description": "RG connects drain to gate (IG = 0), so VG = VD and VGS = VDD - ID*RD.",
        "params": {
            "vdd": 12.0, "rd": 2.0, "rs": 0.0, "rg": 1000.0,
            "vt": 2.0, "k": 1.0,
        },
    },
}


class ParameterError(ValueError):
    """Raised when an input parameter or combination is not valid."""


# ---------------------------------------------------------------------------
# Validation / canonicalisation
# ---------------------------------------------------------------------------

def _number(params: dict, key: str, symbol: str, unit: str) -> float:
    if key not in params:
        raise ParameterError(f"{symbol} is required ({unit})")
    raw = params[key]
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ParameterError(f"{symbol} must be a number in {unit}")
    value = float(raw)
    if not math.isfinite(value):
        raise ParameterError(f"{symbol} must be a finite number in {unit}")
    return value


def _positive(params: dict, key: str, symbol: str, unit: str) -> float:
    value = _number(params, key, symbol, unit)
    if value <= 0:
        raise ParameterError(f"{symbol} must be > 0 {unit} (got {value:g} {unit})")
    return value


def _nonnegative(params: dict, key: str, symbol: str, unit: str) -> float:
    value = _number(params, key, symbol, unit)
    if value < 0:
        raise ParameterError(f"{symbol} must be >= 0 {unit} (got {value:g} {unit})")
    return value


def _optional_rg(params: dict) -> float:
    if "rg" not in params:
        return 1000.0
    return _positive(params, "rg", "RG", "kOhm")


def canonicalize(device: str, bias: str, params: dict) -> dict:
    """Validate inputs, return only the parameters used by this circuit."""
    device = str(device).lower().strip()
    bias = str(bias).lower().strip()
    if device not in DEVICES:
        raise ParameterError(f"Unknown FET device '{device}'")
    if bias not in BIASES:
        raise ParameterError(f"Unknown bias method '{bias}'")
    if (device, bias) not in SUPPORTED:
        raise ParameterError(
            f"{DEVICES[device]['label']} with {BIASES[bias]['label']} is not a supported "
            "Lab 06 combination (supported: EE01-EE09)"
        )
    if not isinstance(params, dict):
        raise ParameterError("params must be a JSON object")

    p: dict = {}
    p["vdd"] = _positive(params, "vdd", "VDD", "V")
    p["rd"] = _positive(params, "rd", "RD", "kOhm")

    if device in ("jfet", "dmosfet"):
        p["idss"] = _positive(params, "idss", "IDSS", "mA")
        vp = _number(params, "vp", "VP", "V")
        if vp >= 0:
            raise ParameterError(
                f"VP = VGS(off) must be < 0 V for N-channel {DEVICES[device]['short']} (got {vp:g} V)"
            )
        p["vp"] = vp
    else:
        p["vt"] = _positive(params, "vt", "VT", "V")
        p["k"] = _positive(params, "k", "K", "mA/V^2")

    if bias == "fixed":
        if "rs" in params and _number(params, "rs", "RS", "kOhm") != 0:
            raise ParameterError("Fixed Bias requires a grounded source (RS = 0 kOhm)")
        p["rs"] = 0.0
        p["rg"] = _optional_rg(params)
        p["vg"] = _number(params, "vg", "VG", "V")
    elif bias == "self":
        p["rs"] = _positive(params, "rs", "RS", "kOhm")
        p["rg"] = _optional_rg(params)
    elif bias == "divider":
        p["r1"] = _positive(params, "r1", "R1", "kOhm")
        p["r2"] = _positive(params, "r2", "R2", "kOhm")
        p["rs"] = _nonnegative(params, "rs", "RS", "kOhm")
        p["vg_divider"] = p["vdd"] * p["r2"] / (p["r1"] + p["r2"])
    else:  # feedback
        if device != "emosfet":
            raise ParameterError("Drain-to-Gate Feedback Bias is only defined for e-MOSFET")
        if "rs" in params and _number(params, "rs", "RS", "kOhm") != 0:
            raise ParameterError("Drain Feedback Bias requires a grounded source (RS = 0 kOhm)")
        p["rs"] = 0.0
        p["rg"] = _optional_rg(params)
    return p


# ---------------------------------------------------------------------------
# Device equations
# ---------------------------------------------------------------------------

def _shockley_id(vgs_v: float, p: dict) -> float:
    if vgs_v <= p["vp"]:
        return 0.0
    return p["idss"] * (1.0 - vgs_v / p["vp"]) ** 2


def _emosfet_id(vgs_v: float, p: dict) -> float:
    if vgs_v <= p["vt"]:
        return 0.0
    return p["k"] * (vgs_v - p["vt"]) ** 2


def _device_id(device: str, vgs_v: float, p: dict) -> float:
    return _emosfet_id(vgs_v, p) if device == "emosfet" else _shockley_id(vgs_v, p)


def _bisect(func, lo: float, hi: float, iterations: int = 200) -> float:
    """Bisection for a monotonic residual bracketed by lo < hi."""
    flo = func(lo)
    fhi = func(hi)
    if abs(flo) < 1e-14:
        return lo
    if abs(fhi) < 1e-14:
        return hi
    if flo * fhi > 0:
        raise ParameterError("Internal solver error: root is not bracketed")
    for _ in range(iterations):
        mid = (lo + hi) / 2.0
        fm = func(mid)
        if abs(fm) < 1e-12 or (hi - lo) < 1e-13:
            return mid
        if flo * fm <= 0:
            hi = mid
            fhi = fm
        else:
            lo = mid
            flo = fm
    return (lo + hi) / 2.0


# ---------------------------------------------------------------------------
# Solvers
# ---------------------------------------------------------------------------

def _solve(device: str, bias: str, p: dict) -> dict:
    """Return dict with status, vgs/id (or None) and solver context."""
    ctx: dict = {}

    if bias == "fixed":
        vgs = p["vg"]
        ctx["vg_bias"] = vgs
        if device == "jfet":
            if vgs > 0:
                return {
                    "status": "MODEL_LIMIT",
                    "vgsq": None, "idq": None,
                    "message": (
                        f"Invalid for N-channel JFET: VGS = VG = {vgs:.3f} V > 0 V "
                        "forward-biases the gate-channel junction. The Shockley model "
                        "requires VP <= VGS <= 0 V, so no Q-point is reported."
                    ),
                    "context": ctx,
                }
            if vgs <= p["vp"]:
                return {"status": "CUTOFF", "vgsq": vgs, "idq": 0.0,
                        "message": (
                            f"Cutoff: VGS = VG = {vgs:.3f} V <= VP = {p['vp']:.3f} V "
                            "-> ID = 0 mA; the Shockley saturation equation is not active."
                        ), "context": ctx}
            idq = _shockley_id(vgs, p)
            return {"status": "PENDING_REGION", "vgsq": vgs, "idq": idq,
                    "context": ctx}
        if device == "dmosfet":
            if vgs <= p["vp"]:
                return {"status": "CUTOFF", "vgsq": vgs, "idq": 0.0,
                        "message": (
                            f"Cutoff: VGS = VG = {vgs:.3f} V <= VP = {p['vp']:.3f} V "
                            "-> ID = 0 mA; the depletion channel is fully pinched off."
                        ), "context": ctx}
            idq = _shockley_id(vgs, p)
            return {"status": "PENDING_REGION", "vgsq": vgs, "idq": idq,
                    "context": ctx}
        # e-MOSFET fixed
        if vgs <= p["vt"]:
            return {"status": "CUTOFF", "vgsq": vgs, "idq": 0.0,
                    "message": (
                        f"Cutoff: VGS = VG = {vgs:.3f} V <= VT = {p['vt']:.3f} V "
                        "-> ID = 0 mA; no inversion channel is formed."
                    ), "context": ctx}
        idq = _emosfet_id(vgs, p)
        return {"status": "PENDING_REGION", "vgsq": vgs, "idq": idq,
                "context": ctx}

    if bias == "self":
        # Gate at 0 V through RG: VGS = -ID*RS, root in (VP, 0).
        rs = p["rs"]

        def residual(vgs: float) -> float:
            return _shockley_id(vgs, p) + vgs / rs

        vgsq = _bisect(residual, p["vp"], 0.0)
        idq = _shockley_id(vgsq, p)
        ctx["vg_bias"] = 0.0
        return {"status": "PENDING_REGION", "vgsq": vgsq, "idq": idq,
                "context": ctx}

    if bias == "divider":
        vg = p["vg_divider"]
        ctx["vg_bias"] = vg
        rs = p["rs"]

        if device in ("jfet", "dmosfet"):
            if rs == 0:
                vgs = vg
                if device == "jfet" and vgs > 0:
                    return {
                        "status": "MODEL_LIMIT",
                        "vgsq": None, "idq": None,
                        "message": (
                            f"Invalid for N-channel JFET: divider gives VGS = VG = {vg:.3f} V > 0 V "
                            "(RS = 0) which forward-biases the gate. The Shockley model requires "
                            "VP <= VGS <= 0 V."
                        ),
                        "context": ctx,
                    }
                if vgs <= p["vp"]:
                    return {"status": "CUTOFF", "vgsq": vgs, "idq": 0.0,
                            "message": (
                                f"Cutoff: VGS = VG = {vgs:.3f} V <= VP = {p['vp']:.3f} V "
                                "-> ID = 0 mA."
                            ), "context": ctx}
                idq = _shockley_id(vgs, p)
                return {"status": "PENDING_REGION", "vgsq": vgs, "idq": idq,
                        "context": ctx}

            def residual(vgs: float) -> float:
                return _shockley_id(vgs, p) + (vgs - vg) / rs

            if device == "jfet":
                g0 = residual(0.0)
                if g0 < -1e-12:
                    return {
                        "status": "MODEL_LIMIT",
                        "vgsq": None, "idq": None,
                        "message": (
                            f"No valid N-channel JFET operating point: VG = {vg:.3f} V and "
                            f"RS = {rs:.3f} kOhm need ID = VG/RS = {vg / rs:.3f} mA > IDSS = "
                            f"{p['idss']:.3f} mA at VGS = 0 V. The intersection would require "
                            "VGS > 0 V (forward-biased gate), outside VP <= VGS <= 0 V."
                        ),
                        "context": ctx,
                    }
                if abs(g0) <= 1e-12:
                    vgsq = 0.0
                    idq = p["idss"]
                    return {"status": "PENDING_REGION", "vgsq": vgsq, "idq": idq,
                            "context": ctx}
                vgsq = _bisect(residual, p["vp"], 0.0)
                idq = _shockley_id(vgsq, p)
                return {"status": "PENDING_REGION", "vgsq": vgsq, "idq": idq,
                        "context": ctx}

            # d-MOSFET divider: positive VGS is allowed.
            hi = max(0.0, vg, 1.0)
            for _ in range(100):
                if residual(hi) >= 0:
                    break
                hi = hi * 2.0 + 1.0
            vgsq = _bisect(residual, p["vp"], hi)
            idq = _shockley_id(vgsq, p)
            return {"status": "PENDING_REGION", "vgsq": vgsq, "idq": idq,
                    "context": ctx}

        # e-MOSFET divider
        vt = p["vt"]
        if vg <= vt:
            # Gate divider voltage is not enough to turn the device on.
            return {"status": "CUTOFF", "vgsq": vg, "idq": 0.0,
                    "message": (
                        f"Cutoff: divider VG = {vg:.3f} V <= VT = {vt:.3f} V -> ID = 0 mA; "
                        "the gate-source voltage cannot form an inversion channel."
                    ), "context": ctx}
        if rs == 0:
            vgsq = vg
            idq = _emosfet_id(vgsq, p)
            return {"status": "PENDING_REGION", "vgsq": vgsq, "idq": idq,
                    "context": ctx}

        def residual_e(vgs: float) -> float:
            return _emosfet_id(vgs, p) + (vgs - vg) / rs

        vgsq = _bisect(residual_e, vt, vg)
        if vgsq <= vt + 1e-12:
            return {"status": "CUTOFF", "vgsq": vg, "idq": 0.0,
                    "message": (
                        f"Cutoff: divider VG = {vg:.3f} V <= VT = {vt:.3f} V -> ID = 0 mA."
                    ), "context": ctx}
        idq = _emosfet_id(vgsq, p)
        return {"status": "PENDING_REGION", "vgsq": vgsq, "idq": idq,
                "context": ctx}

    # feedback (e-MOSFET, source grounded)
    vt = p["vt"]
    rd = p["rd"]
    vdd = p["vdd"]
    if vdd <= vt:
        return {"status": "CUTOFF", "vgsq": vdd, "idq": 0.0,
                "message": (
                    f"Cutoff: VDD = {vdd:.3f} V <= VT = {vt:.3f} V, so VGS = VD can never "
                    "exceed VT -> ID = 0 mA."
                ), "context": ctx}

    def residual_fb(vgs: float) -> float:
        return _emosfet_id(vgs, p) - (vdd - vgs) / rd

    vgsq = _bisect(residual_fb, vt, vdd)
    idq = _emosfet_id(vgsq, p)
    return {"status": "PENDING_REGION", "vgsq": vgsq, "idq": idq,
            "context": ctx}


# ---------------------------------------------------------------------------
# Formatting / graph helpers
# ---------------------------------------------------------------------------

def _fmt(value: float) -> str:
    if abs(value) < 5e-4:
        value = 0.0
    return f"{value:.3f}"


def _nice_ceiling(value: float) -> float:
    """Smallest nice number (1,2,5 x 10^n) >= value."""
    if value <= 0:
        return 1.0
    exponent = math.floor(math.log10(value))
    fraction = value / (10.0 ** exponent)
    if fraction <= 1.0:
        nice = 1.0
    elif fraction <= 2.0:
        nice = 2.0
    elif fraction <= 5.0:
        nice = 5.0
    else:
        nice = 10.0
    return nice * (10.0 ** exponent)


def _linspace(lo: float, hi: float, n: int) -> list[float]:
    if n <= 1:
        return [lo]
    step = (hi - lo) / (n - 1)
    return [lo + i * step for i in range(n)]


def _sample_curve(device: str, p: dict, x_min: float, x_max: float, n: int = 241):
    """Sample the device transfer characteristic over the plotting domain."""
    if device == "jfet":
        hi = min(x_max, 0.0)
        if hi < x_min:
            hi = x_min
        xs = _linspace(x_min, hi, n)
        ys = []
        for x in xs:
            ys.append(0.0 if x <= p["vp"] else _shockley_id(min(x, 0.0), p))
        return [[x, y] for x, y in zip(xs, ys)]
    xs = _linspace(x_min, x_max, n)
    ys = [_device_id(device, x, p) for x in xs]
    return [[x, y] for x, y in zip(xs, ys)]


def _bias_relation_value(bias: str, p: dict, vgs: float):
    if bias == "self":
        return -vgs / p["rs"]
    if bias == "divider":
        if p["rs"] == 0:
            return None
        return (p["vg_divider"] - vgs) / p["rs"]
    if bias == "feedback":
        return (p["vdd"] - vgs) / p["rd"]
    return None


def _build_graphs(device: str, bias: str, p: dict, q: dict | None,
                  status: str) -> dict:
    vg_bias = p.get("vg") if bias == "fixed" else (
        0.0 if bias == "self" else (
            p.get("vg_divider") if bias == "divider" else None
        )
    )
    q_vgs = q["vgsq_v"] if q else None
    q_id = q["idq_ma"] if q else None
    q_vds = q["vdsq_v"] if q else None

    # ----- transfer plane domain -----
    cutoff_v = p["vp"] if device in ("jfet", "dmosfet") else p["vt"]

    if device == "jfet":
        x_min = p["vp"]
        if bias == "fixed" and p["vg"] < p["vp"]:
            x_min = p["vg"]
        if q_vgs is not None:
            x_min = min(x_min, q_vgs)
        x_max = 0.0
        if status == "MODEL_LIMIT":
            if bias == "fixed":
                x_max = max(0.5, p["vg"] * 1.15)
            elif bias == "divider":
                x_max = max(0.5, min(p["vg_divider"], 2.0 * abs(p["vp"])))
            else:
                x_max = 0.5
    elif device == "dmosfet":
        candidates_min = [p["vp"]]
        if bias == "fixed":
            candidates_min.append(p["vg"])
        if q_vgs is not None:
            candidates_min.append(q_vgs)
        x_min = min(candidates_min)
        x_highs = [1.0]
        if q_vgs is not None and q_vgs > 0:
            x_highs.append(q_vgs * 1.35)
        if bias == "fixed" and p["vg"] > 0:
            x_highs.append(p["vg"] * 1.25)
        if bias == "divider" and p["rs"] == 0:
            x_highs.append(p["vg_divider"] * 1.15)
        x_max = max(x_highs)
    else:  # emosfet
        cand_min = [0.0]
        if bias == "fixed" and p["vg"] < 0:
            cand_min.append(p["vg"])
        if q_vgs is not None and q_vgs < 0:
            cand_min.append(q_vgs)
        x_min = min(cand_min)
        x_highs = [max(1.0, 2.0 * p["vt"])]
        if q_vgs is not None and q_vgs > 0:
            x_highs.append(q_vgs * 1.3)
        if bias == "fixed" and p["vg"] > 0:
            x_highs.append(p["vg"] * 1.25)
        if bias == "divider" and p["rs"] == 0:
            x_highs.append(p["vg_divider"] * 1.15)
        x_max = max(x_highs)

    curve = _sample_curve(device, p, x_min, x_max)
    curve_max = max((pt[1] for pt in curve), default=0.0)
    y_raw = max(curve_max, q_id if q_id is not None else 0.0, 1.0)
    y_top = _nice_ceiling(y_raw * 1.12)

    # ----- bias line (sampled & clipped to y range) -----
    if bias == "fixed" or (bias == "divider" and p["rs"] == 0):
        x_bias = vg_bias if bias == "fixed" else p["vg_divider"]
        bias_line = [[x_bias, 0.0], [x_bias, y_top]]
    else:
        xs = _linspace(x_min, x_max, 801)
        pts = []
        for x in xs:
            y = _bias_relation_value(bias, p, x)
            if y is not None and -1e-9 <= y <= y_top + 1e-9:
                pts.append([x, max(0.0, min(y, y_top))])
        if len(pts) >= 2:
            bias_line = [pts[0], pts[-1]]
        else:
            bias_line = []

    # invalid positive-VGS region for JFET
    invalid_region = None
    if device == "jfet" and x_max > 0:
        invalid_region = {
            "x_from": 0.0,
            "x_to": x_max,
            "label": "VGS > 0: outside N-channel JFET model",
        }

    # cutoff region (x < cutoff voltage) inside the displayed domain
    cutoff_region = None
    if cutoff_v > x_min + 1e-9:
        cutoff_region = {
            "x_from": x_min,
            "x_to": min(cutoff_v, x_max),
            "label": f"Cutoff (VGS <= {DEVICES[device]['cutoff_symbol']})",
        }

    bias_labels = {
        "fixed": "Fixed bias: VGS = VG",
        "self": "Self-bias line: VGS = -ID*RS",
        "divider": "Divider bias line: VGS = VG - ID*RS",
        "feedback": "Feedback line: VGS = VDD - ID*RD",
    }
    curve_labels = {
        "jfet": "Shockley transfer curve",
        "dmosfet": "Shockley transfer curve (d-MOSFET)",
        "emosfet": "Square-law transfer curve",
    }

    # ----- drain load line plane -----
    total_r = p["rd"] + p["rs"]
    y_intercept = p["vdd"] / total_r
    load_y_raw = max(y_intercept, q_id if q_id is not None else 0.0)
    load_y_top = _nice_ceiling(load_y_raw * 1.08)

    return {
        "transfer": {
            "x_label": "VGS (V)",
            "y_label": "ID (mA)",
            "x_domain": [x_min, x_max],
            "y_domain": [0.0, y_top],
            "curve": curve,
            "curve_label": curve_labels[device],
            "bias_line": bias_line,
            "bias_label": bias_labels[bias],
            "q_point": [q_vgs, q_id] if q is not None else None,
            "threshold_v": p["vt"] if device == "emosfet" else p["vp"],
            "cutoff_boundary_v": cutoff_v,
            "cutoff_symbol": DEVICES[device]["cutoff_symbol"],
            "cutoff_region": cutoff_region,
            "invalid_region": invalid_region,
        },
        "load": {
            "x_label": "VDS (V)",
            "y_label": "ID (mA)",
            "x_domain": [0.0, p["vdd"]],
            "y_domain": [0.0, load_y_top],
            "load_line": [[0.0, y_intercept], [p["vdd"], 0.0]],
            "load_label": "DC drain load line: ID = (VDD - VDS)/(RD + RS)",
            "q_point": [q_vds, q_id] if q is not None else None,
        },
    }


def _build_steps(device: str, bias: str, p: dict, q: dict | None,
                 status: str, message: str) -> list[dict]:
    steps: list[dict] = []
    is_emosfet = device == "emosfet"

    # 1. Device model
    if is_emosfet:
        steps.append({
            "label": "Device model",
            "text": (
                f"{DEVICES[device]['label']}: ID = K(VGS - VT)^2 for VGS > VT "
                f"(K = {_fmt(p['k'])} mA/V^2, VT = {_fmt(p['vt'])} V). "
                "Cutoff when VGS <= VT."
            ),
        })
    else:
        steps.append({
            "label": "Device model",
            "text": (
                f"{DEVICES[device]['label']}: ID = IDSS(1 - VGS/VP)^2 "
                f"(IDSS = {_fmt(p['idss'])} mA, VP = {_fmt(p['vp'])} V). "
                + ("Valid for VP <= VGS <= 0 V; VGS > 0 V is outside the N-channel JFET model."
                   if device == "jfet" else
                   "Valid for VGS >= VP; positive VGS (enhancement) is allowed.")
            ),
        })

    # 2. Bias relation
    if bias == "fixed":
        bias_text = (
            f"Fixed bias: VGS = VG = {_fmt(p['vg'])} V "
            f"(source grounded, RS = 0; IG = 0 so RG = {_fmt(p.get('rg', 0.0))} kOhm has no DC drop)."
        )
    elif bias == "self":
        bias_text = (
            f"Self-bias: VG = 0 V through RG = {_fmt(p.get('rg', 1000.0))} kOhm, so "
            f"VGS = -ID*RS and VS = ID*RS with RS = {_fmt(p['rs'])} kOhm. "
            "Intersect this line with the device transfer curve on the VGS-ID plane."
        )
    elif bias == "divider":
        bias_text = (
            f"Voltage divider: VG = VDD*R2/(R1+R2) = {_fmt(p['vdd'])}*{_fmt(p['r2'])}/"
            f"({_fmt(p['r1'])}+{_fmt(p['r2'])}) = {_fmt(p['vg_divider'])} V; "
            f"VGS = VG - ID*RS = {_fmt(p['vg_divider'])} - ID*{_fmt(p['rs'])}."
        )
    else:
        bias_text = (
            f"Drain-to-gate feedback: IG = 0 through RG = {_fmt(p.get('rg', 1000.0))} kOhm, "
            f"so VG = VD and VGS = VD = VDD - ID*RD = {_fmt(p['vdd'])} - ID*{_fmt(p['rd'])} "
            "(source grounded)."
        )
    steps.append({"label": "Bias relation", "text": bias_text})

    # 3. Solve / state
    if q is not None:
        vgsq = q["vgsq_v"]
        idq = q["idq_ma"]
        if status == "CUTOFF":
            if is_emosfet:
                state = (
                    f"VGSQ = {_fmt(vgsq)} V <= VT = {_fmt(p['vt'])} V -> Cutoff: "
                    "IDQ = 0.000 mA (threshold square-law is off)."
                )
            else:
                state = (
                    f"VGSQ = {_fmt(vgsq)} V <= VP = {_fmt(p['vp'])} V -> Cutoff: "
                    "IDQ = 0.000 mA (Shockley equation not active)."
                )
            steps.append({"label": "Operating state", "text": state})
        elif is_emosfet:
            steps.append({
                "label": "Device current",
                "text": (
                    f"ID = K(VGSQ - VT)^2 = {_fmt(p['k'])}({_fmt(vgsq)} - {_fmt(p['vt'])})^2 "
                    f"= {_fmt(idq)} mA at VGSQ = {_fmt(vgsq)} V."
                ),
            })
        else:
            steps.append({
                "label": "Device current",
                "text": (
                    f"ID = IDSS(1 - VGSQ/VP)^2 = {_fmt(p['idss'])}"
                    f"(1 - ({_fmt(vgsq)})/({_fmt(p['vp'])}))^2 = {_fmt(idq)} mA "
                    f"at VGSQ = {_fmt(vgsq)} V."
                ),
            })

        # 4. Node voltages
        steps.append({
            "label": "Node voltages",
            "text": (
                f"VS = IDQ*RS = {_fmt(idq)}*{_fmt(p['rs'])} = {_fmt(q['vs_v'])} V; "
                f"VD = VDD - IDQ*RD = {_fmt(p['vdd'])} - {_fmt(idq)}*{_fmt(p['rd'])} = "
                f"{_fmt(q['vd_v'])} V; VG = {_fmt(q['vg_v'])} V. "
                f"VGS = VG - VS = {_fmt(vgsq)} V; VDS = VD - VS = {_fmt(q['vdsq_v'])} V."
            ),
        })

        # 5. Region check
        if status == "CUTOFF":
            region_text = (
                "Operating state is Cutoff, so the saturation Q-point model is not active. "
                "No conducting Q-point is verified."
            )
        else:
            sym = "VT" if is_emosfet else "VP"
            req = q["vds_required_v"]
            mark = "PASS" if q["region_ok"] else "FAIL"
            relation = ">=" if q["region_ok"] else "<"
            if q["region_ok"]:
                outcome = "Saturation: device model valid for this Q-point."
            else:
                outcome = (
                    "Outside saturation model: the result is flagged WARNING and is not "
                    "confirmed as a valid Q-point."
                )
            region_text = (
                f"VDS {relation} VGS - {sym}: {_fmt(q['vdsq_v'])} V {relation} "
                f"{_fmt(vgsq)} - ({_fmt(p['vt'] if is_emosfet else p['vp'])}) = "
                f"{_fmt(req)} V -> {mark}. {outcome}"
            )
        steps.append({"label": "Operating region", "text": region_text})
    else:
        steps.append({
            "label": "Operating state",
            "text": "No valid physical Q-point is reported for this input: " + message,
        })

    return steps


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze(device: str, bias: str, params: dict) -> dict:
    """Analyze one device/bias configuration and return a JSON-ready result."""
    device = str(device).lower().strip()
    bias = str(bias).lower().strip()
    p = canonicalize(device, bias, params)

    solved = _solve(device, bias, p)
    status = solved["status"]
    ctx = solved["context"]
    vgsq = solved.get("vgsq")
    idq = solved.get("idq")

    q = None
    message = solved.get("message", "")

    if status != "MODEL_LIMIT":
        assert vgsq is not None and idq is not None
        vs = idq * p["rs"]
        vd = p["vdd"] - idq * p["rd"]
        if bias == "fixed":
            vg = p["vg"]
        elif bias == "self":
            vg = 0.0
        elif bias == "divider":
            vg = p["vg_divider"]
        else:
            vg = vd
        vds = vd - vs
        required = vgsq - (p["vt"] if device == "emosfet" else p["vp"])

        if status == "CUTOFF":
            status = "CUTOFF"
            region_ok = None
        else:
            region_ok = bool(vds >= required - TOL)
            status = "SATURATION" if region_ok else "WARNING"
            sym = "VT" if device == "emosfet" else "VP"
            if region_ok:
                message = (
                    f"VDS = {_fmt(vds)} V >= VGS - {sym} = {_fmt(required)} V -> "
                    "Saturation; the device model is valid for this Q-point."
                )
            else:
                message = (
                    "WARNING: outside saturation model: "
                    f"VDS = {_fmt(vds)} V < VGS - {sym} = {_fmt(required)} V. "
                    "The saturation equation does not guarantee this operating point; "
                    "computed values are shown for analysis only."
                )

        q = {
            "idq_ma": idq,
            "vgsq_v": vgsq,
            "vdsq_v": vds,
            "vg_v": vg,
            "vs_v": vs,
            "vd_v": vd,
            "vds_required_v": required,
            "region_ok": region_ok,
            "gate_resistor_kohm": p.get("rg"),
        }

    status_labels = {
        "SATURATION": "Saturation - model valid",
        "CUTOFF": "Cutoff",
        "WARNING": "Warning - outside saturation model",
        "MODEL_LIMIT": "No valid Q-point - outside device model",
    }
    verified = status == "SATURATION"

    steps = _build_steps(device, bias, p, q, status, message)
    graphs = _build_graphs(device, bias, p, q, status)

    # Keep a serialisable copy of the canonical parameters (drop internal helper keys).
    params_used = dict(p)

    device_info = DEVICES[device]
    bias_info = BIASES[bias]
    case_id = SUPPORTED[(device, bias)]

    equations = {
        "device": device_info["equation"],
        "bias": bias_info["equation"],
        "region": (
            "VDS >= VGS - VT (e-MOSFET conducting region)"
            if device == "emosfet" else
            "VDS >= VGS - VP (JFET / d-MOSFET saturation)"
        ),
        "steps": steps,
    }

    return {
        "ok": True,
        "case_id": case_id,
        "device": device,
        "device_label": device_info["label"],
        "device_short": device_info["short"],
        "model_label": device_info["model"],
        "bias": bias,
        "bias_label": bias_info["label"],
        "params": params_used,
        "status": status,
        "status_label": status_labels[status],
        "verified": verified,
        "message": message,
        "qpoint": q,
        "equations": equations,
        "graphs": graphs,
        "units": {
            "current": "mA",
            "resistance": "kOhm",
            "voltage": "V",
            "K": "mA/V^2",
            "reference": "All voltages referenced to circuit ground (0 V); mA x kOhm = V.",
        },
    }


def list_cases() -> list[dict]:
    """Return metadata and preset parameters for EE01-EE09."""
    items = []
    for case_id, case in CASES.items():
        device = case["device"]
        bias = case["bias"]
        items.append({
            "id": case_id,
            "device": device,
            "device_label": DEVICES[device]["label"],
            "device_short": DEVICES[device]["short"],
            "bias": bias,
            "bias_label": BIASES[bias]["label"],
            "title": case["title"],
            "description": case["description"],
            "params": copy.deepcopy(case["params"]),
        })
    return items


def device_metadata() -> dict:
    return copy.deepcopy(DEVICES)


def bias_metadata() -> dict:
    return copy.deepcopy(BIASES)
