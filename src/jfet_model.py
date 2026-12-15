"""N-channel JFET transfer characteristic (Shockley model).

Units: currents in mA, voltages in V (mA x kOhm = V).
"""


def validate_jfet_params(idss_ma: float, vp_v: float) -> None:
    """Validate JFET parameters, raising ValueError when invalid."""
    if idss_ma <= 0:
        raise ValueError(f"IDSS must be > 0 (got {idss_ma} mA)")
    if vp_v >= 0:
        raise ValueError(
            f"VP must be negative for N-channel JFET (got {vp_v} V)"
        )


def id_current(vgs_v: float, idss_ma: float, vp_v: float) -> float:
    """Return drain current ID (mA) for a given VGS (V).

    - vgs > 0             -> ValueError (outside N-channel JFET model)
    - vgs <= vp (cutoff)  -> 0.0
    - otherwise           -> Shockley: ID = IDSS * (1 - VGS/VP)^2
    """
    if vgs_v > 0:
        raise ValueError(
            f"VGS > 0 is outside the N-channel JFET model (got {vgs_v} V)"
        )
    if vgs_v <= vp_v:
        return 0.0
    return idss_ma * (1.0 - vgs_v / vp_v) ** 2


def transfer_curve(
    idss_ma: float, vp_v: float, n_points: int = 101
) -> list[tuple[float, float]]:
    """Return [(vgs_v, id_ma), ...] sampled from VP to 0 inclusive."""
    validate_jfet_params(idss_ma, vp_v)
    if n_points < 2:
        raise ValueError(f"n_points must be >= 2 (got {n_points})")
    step = (0.0 - vp_v) / (n_points - 1)
    return [
        (vp_v + i * step, id_current(vp_v + i * step, idss_ma, vp_v))
        for i in range(n_points)
    ]
