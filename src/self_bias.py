"""N-channel JFET self-bias (DC) analysis.

Units: currents in mA, resistances in kOhm, voltages in V (mA x kOhm = V).
"""

from src.jfet_model import id_current, validate_jfet_params


def validate_circuit_params(vdd_v: float, rd_kohm: float, rs_kohm: float) -> None:
    """Validate circuit values, raising ValueError when invalid."""
    if vdd_v <= 0:
        raise ValueError(f"VDD must be > 0 (got {vdd_v} V)")
    if rd_kohm <= 0:
        raise ValueError(f"RD must be > 0 (got {rd_kohm} kOhm)")
    if rs_kohm <= 0:
        raise ValueError(f"RS must be > 0 (got {rs_kohm} kOhm)")


def check_region(
    vds_v: float, vgs_v: float, vp_v: float
) -> tuple[bool, float]:
    """Return (is_saturation, required_min) for VDS >= VGS - VP."""
    required_min = vgs_v - vp_v
    return (vds_v >= required_min - 1e-9, required_min)


def self_bias_qpoint(
    vdd_v: float,
    rd_kohm: float,
    rs_kohm: float,
    idss_ma: float,
    vp_v: float,
) -> dict:
    """Solve the self-bias Q-point: VGS = -ID*RS intersected with Shockley.

    Uses bisection on the residual g(VGS) = ID(VGS) + VGS/RS over [VP, 0].
    The root is unique in that range for RS > 0, so it is the physical root.
    """
    validate_circuit_params(vdd_v, rd_kohm, rs_kohm)
    validate_jfet_params(idss_ma, vp_v)

    def g(vgs_v: float) -> float:
        # Shockley current minus self-bias line current (-VGS/RS)
        return id_current(vgs_v, idss_ma, vp_v) + vgs_v / rs_kohm

    lo, hi = vp_v, 0.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if g(mid) > 0:
            hi = mid
        else:
            lo = mid
    vgsq_v = (lo + hi) / 2.0
    idq_ma = id_current(vgsq_v, idss_ma, vp_v)
    vdsq_v = vdd_v - idq_ma * (rd_kohm + rs_kohm)
    is_sat, required = check_region(vdsq_v, vgsq_v, vp_v)

    return {
        "idq_ma": idq_ma,
        "vgsq_v": vgsq_v,
        "vdsq_v": vdsq_v,
        "region": "Saturation" if is_sat else "WARNING",
        "valid": is_sat,
        "message": (
            ""
            if is_sat
            else f"outside saturation model: VDS={vdsq_v:.3f} V < VGS-VP={required:.3f} V"
        ),
    }
