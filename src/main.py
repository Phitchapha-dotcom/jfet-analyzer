"""JFET Analyzer CLI.

Computes:
- N-channel JFET transfer curve (Shockley model) -> plot
- DC self-bias Q-point with saturation check -> WARNING when model fails

Units: currents in mA, resistances in kOhm, voltages in V (mA x kOhm = V).
"""

import argparse
import os

from src.jfet_model import transfer_curve, validate_jfet_params
from src.self_bias import self_bias_qpoint, validate_circuit_params


def build_argparser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="N-channel JFET transfer curve + self-bias Q-point"
    )
    parser.add_argument(
        "--idss", type=float, default=8.0, help="IDSS in mA (default: 8)"
    )
    parser.add_argument(
        "--vp", type=float, default=-4.0, help="VP in V, negative (default: -4)"
    )
    parser.add_argument(
        "--vdd", type=float, default=15.0, help="VDD in V (default: 15)"
    )
    parser.add_argument(
        "--rd", type=float, default=2.0, help="RD in kOhm (default: 2)"
    )
    parser.add_argument(
        "--rs", type=float, default=1.0, help="RS in kOhm (default: 1)"
    )
    parser.add_argument(
        "--n-points", type=int, default=101, help="number of curve samples (default: 101)"
    )
    parser.add_argument(
        "--out",
        default=os.path.join("outputs", "transfer_curve.png"),
        help="output PNG path",
    )
    parser.add_argument(
        "--no-show", action="store_true", help="do not open the plot window"
    )
    return parser


def plot_transfer(curve, path: str, show: bool = True) -> None:
    """Plot ID (mA) vs VGS (V) and save to path."""
    import matplotlib

    if not show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    vgs = [v for v, _ in curve]
    ids = [i for _, i in curve]

    plt.figure(figsize=(7, 4.5))
    plt.plot(vgs, ids, color="#07766e", linewidth=2)
    plt.xlabel("VGS (V)")
    plt.ylabel("ID (mA)")
    plt.title("N-channel JFET Transfer Curve")
    plt.grid(True, alpha=0.3)

    out_dir = os.path.dirname(path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    plt.savefig(path, dpi=120, bbox_inches="tight")
    if show:
        plt.show()
    plt.close()


def run(argv=None) -> int:
    args = build_argparser().parse_args(argv)
    try:
        validate_jfet_params(args.idss, args.vp)
        validate_circuit_params(args.vdd, args.rd, args.rs)
        curve = transfer_curve(args.idss, args.vp, args.n_points)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 2

    plot_transfer(curve, args.out, show=not args.no_show)
    q = self_bias_qpoint(args.vdd, args.rd, args.rs, args.idss, args.vp)

    print(f"IDSS = {args.idss:.3f} mA, VP = {args.vp:.3f} V")
    print(
        f"VDD = {args.vdd:.3f} V, RD = {args.rd:.3f} kOhm, RS = {args.rs:.3f} kOhm"
    )
    print(
        f"Transfer curve: {len(curve)} points, "
        f"VGS from {curve[0][0]:.3f} V to {curve[-1][0]:.3f} V"
    )
    print(f"ID at VGS=VP : {curve[0][1]:.3f} mA (cutoff)")
    print(f"ID at VGS=0  : {curve[-1][1]:.3f} mA (IDSS)")
    print(f"Saved plot   : {args.out}")
    print("--- Self-Bias Q-point ---")
    print(f"IDQ    = {q['idq_ma']:.3f} mA")
    print(f"VGSQ   = {q['vgsq_v']:.3f} V")
    print(f"VDSQ   = {q['vdsq_v']:.3f} V")
    print(f"Region = {q['region']}")
    if not q["valid"]:
        print(f"WARNING: {q['message']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
