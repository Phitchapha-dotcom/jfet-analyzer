import copy
import json
import math
import unittest

from src.fet_engine import (
    CASES,
    ParameterError,
    analyze,
    bias_metadata,
    device_metadata,
    list_cases,
)


EXPECTED = {
    "EE01": (4.5, -1.0, 10.5),
    "EE02": (2.0, -2.0, 9.0),
    "EE03": (4.1270, -1.1270, 6.7460),
    "EE04": (12.5, 1.0, 8.75),
    "EE05": (2.0, -2.0, 9.0),
    "EE06": (11.2660, 0.7468, 7.1138),
    "EE07": (4.0, 4.0, 7.0),
    "EE08": (2.0, 4.0, 10.0),
    "EE09": (4.0, 4.0, 4.0),
}


def run_case(case_id):
    case = CASES[case_id]
    return analyze(case["device"], case["bias"], case["params"])


def all_finite(value):
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return True
    if isinstance(value, (int, float)):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(all_finite(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return all(all_finite(v) for v in value)
    return True


class TestCaseCatalog(unittest.TestCase):
    def test_catalog_has_all_nine_required_cases_in_order(self):
        cases = list_cases()
        self.assertEqual([c["id"] for c in cases], [f"EE0{i}" for i in range(1, 10)])

    def test_catalog_combinations_match_lab_matrix(self):
        combos = [(c["device"], c["bias"]) for c in list_cases()]
        expected = [
            ("jfet", "fixed"), ("jfet", "self"), ("jfet", "divider"),
            ("dmosfet", "fixed"), ("dmosfet", "self"), ("dmosfet", "divider"),
            ("emosfet", "fixed"), ("emosfet", "divider"), ("emosfet", "feedback"),
        ]
        self.assertEqual(combos, expected)

    def test_catalog_presets_are_copies(self):
        cases = list_cases()
        cases[0]["params"]["vdd"] = 999.0
        self.assertEqual(CASES["EE01"]["params"]["vdd"], 15.0)

    def test_metadata_lists_three_devices_and_four_biases(self):
        self.assertEqual(set(device_metadata()), {"jfet", "dmosfet", "emosfet"})
        self.assertEqual(set(bias_metadata()), {"fixed", "self", "divider", "feedback"})


class TestRequiredCases(unittest.TestCase):
    def test_ee01_to_ee09_expected_q_points(self):
        for case_id, (idq, vgsq, vdsq) in EXPECTED.items():
            with self.subTest(case=case_id):
                result = run_case(case_id)
                self.assertTrue(result["ok"])
                self.assertEqual(result["case_id"], case_id)
                self.assertEqual(result["status"], "SATURATION")
                self.assertTrue(result["verified"])
                q = result["qpoint"]
                self.assertIsNotNone(q)
                self.assertAlmostEqual(q["idq_ma"], idq, places=3)
                self.assertAlmostEqual(q["vgsq_v"], vgsq, places=3)
                self.assertAlmostEqual(q["vdsq_v"], vdsq, places=3)
                self.assertTrue(q["region_ok"])

    def test_node_voltages_and_identity_equations(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                case = CASES[case_id]
                p = case["params"]
                result = analyze(case["device"], case["bias"], p)
                q = result["qpoint"]
                self.assertAlmostEqual(q["vs_v"], q["idq_ma"] * result["params"]["rs"], places=9)
                self.assertAlmostEqual(q["vd_v"], p["vdd"] - q["idq_ma"] * p["rd"], places=9)
                self.assertAlmostEqual(q["vdsq_v"], q["vd_v"] - q["vs_v"], places=9)
                self.assertAlmostEqual(q["vgsq_v"], q["vg_v"] - q["vs_v"], places=9)
                expected_req = q["vgsq_v"] - (
                    result["params"].get("vt", result["params"].get("vp"))
                )
                self.assertAlmostEqual(q["vds_required_v"], expected_req, places=9)

    def test_bias_specific_node_reference(self):
        self.assertAlmostEqual(run_case("EE01")["qpoint"]["vg_v"], -1.0, places=9)
        self.assertAlmostEqual(run_case("EE02")["qpoint"]["vg_v"], 0.0, places=9)
        self.assertAlmostEqual(run_case("EE03")["qpoint"]["vg_v"], 3.0, places=9)
        self.assertAlmostEqual(run_case("EE08")["qpoint"]["vg_v"], 5.0, places=9)
        ee09 = run_case("EE09")["qpoint"]
        self.assertAlmostEqual(ee09["vg_v"], ee09["vd_v"], places=9)
        self.assertAlmostEqual(ee09["vs_v"], 0.0, places=9)
        self.assertAlmostEqual(run_case("EE04")["qpoint"]["vg_v"], 1.0, places=9)

    def test_results_are_json_serializable_and_finite(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                result = run_case(case_id)
                text = json.dumps(result)
                self.assertIn(case_id, text)
                self.assertTrue(all_finite(result))


class TestStatusSemantics(unittest.TestCase):
    def test_ee02_low_vdd_is_warning_not_verified(self):
        p = dict(CASES["EE02"]["params"], vdd=6.0)
        result = analyze("jfet", "self", p)
        self.assertEqual(result["status"], "WARNING")
        self.assertFalse(result["verified"])
        q = result["qpoint"]
        self.assertAlmostEqual(q["idq_ma"], 2.0, places=4)
        self.assertAlmostEqual(q["vgsq_v"], -2.0, places=4)
        self.assertAlmostEqual(q["vdsq_v"], 0.0, places=4)
        self.assertFalse(q["region_ok"])
        self.assertIn("outside saturation model", result["message"])
        self.assertIsNotNone(result["graphs"]["transfer"]["q_point"])
        self.assertIsNotNone(result["graphs"]["load"]["q_point"])

    def test_saturation_boundary_is_inclusive(self):
        # EE02: IDQ = 2 mA, VGSQ = -2 V, required VDS = 2 V.
        p = dict(CASES["EE02"]["params"], vdd=8.0)
        at_boundary = analyze("jfet", "self", p)
        self.assertAlmostEqual(at_boundary["qpoint"]["vdsq_v"], 2.0, places=6)
        self.assertEqual(at_boundary["status"], "SATURATION")
        below = analyze("jfet", "self", dict(CASES["EE02"]["params"], vdd=7.999))
        self.assertEqual(below["status"], "WARNING")

    def test_emosfet_fixed_cutoff_below_threshold(self):
        p = dict(CASES["EE07"]["params"], vg=1.5)
        result = analyze("emosfet", "fixed", p)
        self.assertEqual(result["status"], "CUTOFF")
        self.assertFalse(result["verified"])
        q = result["qpoint"]
        self.assertIsNotNone(q)
        self.assertAlmostEqual(q["idq_ma"], 0.0)
        self.assertAlmostEqual(q["vgsq_v"], 1.5)
        self.assertAlmostEqual(q["vdsq_v"], 15.0)
        self.assertAlmostEqual(q["vd_v"], 15.0)
        self.assertIsNone(q["region_ok"])
        self.assertIn("Cutoff", result["message"])

    def test_emosfet_fixed_at_threshold_is_cutoff(self):
        result = analyze("emosfet", "fixed", dict(CASES["EE07"]["params"], vg=2.0))
        self.assertEqual(result["status"], "CUTOFF")
        self.assertAlmostEqual(result["qpoint"]["idq_ma"], 0.0)

    def test_emosfet_fixed_low_vdd_gives_warning_negative_vds(self):
        result = analyze("emosfet", "fixed", dict(CASES["EE07"]["params"], vdd=5.0))
        self.assertEqual(result["status"], "WARNING")
        q = result["qpoint"]
        self.assertAlmostEqual(q["idq_ma"], 4.0, places=4)
        self.assertAlmostEqual(q["vdsq_v"], -3.0, places=4)
        self.assertFalse(q["region_ok"])
        self.assertIn("WARNING", result["message"])

    def test_feedback_cutoff_when_vdd_cannot_exceed_threshold(self):
        for vdd in (1.0, 2.0):
            with self.subTest(vdd=vdd):
                result = analyze(
                    "emosfet", "feedback",
                    dict(CASES["EE09"]["params"], vdd=vdd),
                )
                self.assertEqual(result["status"], "CUTOFF")
                self.assertAlmostEqual(result["qpoint"]["idq_ma"], 0.0)
                self.assertAlmostEqual(result["qpoint"]["vgsq_v"], vdd)

    def test_jfet_cutoff_at_and_below_vp(self):
        for vg in (-4.0, -5.0):
            with self.subTest(vg=vg):
                result = analyze("jfet", "fixed", dict(CASES["EE01"]["params"], vg=vg))
                self.assertEqual(result["status"], "CUTOFF")
                q = result["qpoint"]
                self.assertAlmostEqual(q["idq_ma"], 0.0)
                self.assertAlmostEqual(q["vgsq_v"], vg)
                self.assertAlmostEqual(q["vdsq_v"], 15.0)

    def test_jfet_fixed_positive_vgs_is_model_limit_with_no_qpoint(self):
        result = analyze("jfet", "fixed", dict(CASES["EE01"]["params"], vg=1.0))
        self.assertEqual(result["status"], "MODEL_LIMIT")
        self.assertFalse(result["verified"])
        self.assertIsNone(result["qpoint"])
        self.assertIn("forward-biases", result["message"])
        self.assertIsNone(result["graphs"]["transfer"]["q_point"])
        self.assertIsNone(result["graphs"]["load"]["q_point"])
        self.assertIn("> 0 V", result["message"])
        self.assertIn("forward-biases", result["message"])
        self.assertIsNotNone(result["graphs"]["transfer"]["invalid_region"])

    def test_jfet_divider_requiring_positive_vgs_is_model_limit(self):
        # VG = 15*400/(100+400) = 12 V; VG/RS = 12 mA > IDSS = 8 mA.
        p = dict(CASES["EE03"]["params"], r1=100.0, r2=400.0)
        result = analyze("jfet", "divider", p)
        self.assertEqual(result["status"], "MODEL_LIMIT")
        self.assertIsNone(result["qpoint"])
        self.assertIn("No valid N-channel JFET operating point", result["message"])

    def test_jfet_divider_with_rs_zero_and_positive_vg_is_model_limit(self):
        result = analyze("jfet", "divider", dict(CASES["EE03"]["params"], rs=0.0))
        self.assertEqual(result["status"], "MODEL_LIMIT")
        self.assertIsNone(result["qpoint"])

    def test_dmosfet_divider_rs_zero_computes_shockley_point_then_regions(self):
        p = dict(CASES["EE06"]["params"], rs=0.0)
        result = analyze("dmosfet", "divider", p)
        q = result["qpoint"]
        self.assertAlmostEqual(q["vgsq_v"], 3.0, places=6)
        self.assertAlmostEqual(q["idq_ma"], 8.0 * (1.0 - 3.0 / -4.0) ** 2, places=5)
        self.assertEqual(q["vs_v"], 0.0)
        self.assertEqual(result["status"], "WARNING")

    def test_dmosfet_accepts_zero_and_positive_vgs_but_cutoff_below_vp(self):
        zero = analyze("dmosfet", "fixed", dict(CASES["EE04"]["params"], vg=0.0))
        self.assertEqual(zero["status"], "SATURATION")
        self.assertAlmostEqual(zero["qpoint"]["idq_ma"], 8.0, places=5)
        pos = analyze("dmosfet", "fixed", dict(CASES["EE04"]["params"], vg=2.0))
        self.assertEqual(pos["status"], "SATURATION")
        self.assertAlmostEqual(pos["qpoint"]["idq_ma"], 8.0 * (1.5) ** 2, places=5)
        cutoff = analyze("dmosfet", "fixed", dict(CASES["EE04"]["params"], vg=-4.0))
        self.assertEqual(cutoff["status"], "CUTOFF")
        self.assertAlmostEqual(cutoff["qpoint"]["idq_ma"], 0.0)

    def test_emosfet_divider_cutoff_when_gate_divider_below_threshold(self):
        # VG = 15*100/(200+100) = 5 V; raise VT above VG.
        p = dict(CASES["EE08"]["params"], vt=6.0)
        result = analyze("emosfet", "divider", p)
        self.assertEqual(result["status"], "CUTOFF")
        self.assertAlmostEqual(result["qpoint"]["idq_ma"], 0.0)
        self.assertAlmostEqual(result["qpoint"]["vgsq_v"], 5.0)


class TestPhysicalRoots(unittest.TestCase):
    def test_self_bias_selects_physical_root_not_second_quadratic_root(self):
        result = run_case("EE02")
        q = result["qpoint"]
        self.assertAlmostEqual(q["idq_ma"], 2.0, places=5)
        self.assertNotAlmostEqual(q["idq_ma"], 8.0, places=2)
        vp = CASES["EE02"]["params"]["vp"]
        self.assertLess(q["vgsq_v"], 0.0)
        self.assertGreater(q["vgsq_v"], vp)

    def test_jfet_divider_selects_negative_vgs_root(self):
        q = run_case("EE03")["qpoint"]
        self.assertAlmostEqual(q["vgsq_v"], -1.1270166538, places=6)
        self.assertGreater(q["vgsq_v"], CASES["EE03"]["params"]["vp"])
        self.assertLessEqual(q["vgsq_v"], 0.0)

    def test_emosfet_divider_selects_physical_root_above_threshold(self):
        q = run_case("EE08")["qpoint"]
        self.assertAlmostEqual(q["vgsq_v"], 4.0, places=6)
        self.assertGreater(q["vgsq_v"], CASES["EE08"]["params"]["vt"])
        self.assertAlmostEqual(q["idq_ma"], 2.0, places=6)

    def test_feedback_solution_satisfies_both_relations(self):
        result = run_case("EE09")
        q = result["qpoint"]
        k = CASES["EE09"]["params"]["k"]
        vt = CASES["EE09"]["params"]["vt"]
        vdd = CASES["EE09"]["params"]["vdd"]
        rd = CASES["EE09"]["params"]["rd"]
        self.assertAlmostEqual(q["idq_ma"], k * (q["vgsq_v"] - vt) ** 2, places=6)
        self.assertAlmostEqual(q["vgsq_v"], vdd - q["idq_ma"] * rd, places=6)

    def test_ee02_sensitivity_rs_decreases_raises_current(self):
        p = dict(CASES["EE02"]["params"], rs=0.5)
        result = analyze("jfet", "self", p)
        q = result["qpoint"]
        self.assertEqual(result["status"], "SATURATION")
        self.assertAlmostEqual(q["idq_ma"], 3.05572809, places=5)
        self.assertAlmostEqual(q["vgsq_v"], -1.52786405, places=5)
        self.assertAlmostEqual(q["vdsq_v"], 7.36067977, places=5)


class TestGraphsAndEquations(unittest.TestCase):
    def _bias_line_id(self, device, bias, p, vgs):
        if bias == "self":
            return -vgs / p["rs"]
        if bias == "divider":
            vg = p["vdd"] * p["r2"] / (p["r1"] + p["r2"])
            return (vg - vgs) / p["rs"]
        if bias == "feedback":
            return (p["vdd"] - vgs) / p["rd"]
        return None

    def test_q_marker_matches_qpoint_in_both_graphs(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                result = run_case(case_id)
                q = result["qpoint"]
                transfer = result["graphs"]["transfer"]
                load = result["graphs"]["load"]
                self.assertEqual(len(transfer["q_point"]), 2)
                self.assertAlmostEqual(transfer["q_point"][0], q["vgsq_v"], places=9)
                self.assertAlmostEqual(transfer["q_point"][1], q["idq_ma"], places=9)
                self.assertAlmostEqual(load["q_point"][0], q["vdsq_v"], places=9)
                self.assertAlmostEqual(load["q_point"][1], q["idq_ma"], places=9)

    def test_q_point_lies_on_device_transfer_curve(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                result = run_case(case_id)
                q = result["qpoint"]
                p = result["params"]
                if result["device"] == "emosfet":
                    expected = p["k"] * (q["vgsq_v"] - p["vt"]) ** 2
                else:
                    expected = p["idss"] * (1.0 - q["vgsq_v"] / p["vp"]) ** 2
                self.assertAlmostEqual(q["idq_ma"], expected, places=6)
                curve = result["graphs"]["transfer"]["curve"]
                self.assertGreater(len(curve), 10)
                xs = [pt[0] for pt in curve]
                ys = [pt[1] for pt in curve]
                self.assertTrue(all(b >= a - 1e-9 for a, b in zip(xs, xs[1:])))
                self.assertTrue(all(y >= -1e-9 for y in ys))
                self.assertLessEqual(min(xs) - 1e-9, q["vgsq_v"])
                self.assertGreaterEqual(max(xs) + 1e-9, q["vgsq_v"])

    def test_q_point_lies_on_bias_line(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                result = run_case(case_id)
                q = result["qpoint"]
                p = result["params"]
                bias = result["bias"]
                transfer = result["graphs"]["transfer"]
                if bias == "fixed":
                    self.assertEqual(len(transfer["bias_line"]), 2)
                    self.assertAlmostEqual(transfer["bias_line"][0][0], p["vg"], places=9)
                    self.assertAlmostEqual(transfer["bias_line"][1][0], p["vg"], places=9)
                    self.assertAlmostEqual(q["vgsq_v"], p["vg"], places=9)
                else:
                    expected_id = self._bias_line_id(result["device"], bias, p, q["vgsq_v"])
                    self.assertAlmostEqual(q["idq_ma"], expected_id, places=6)
                    self.assertEqual(len(transfer["bias_line"]), 2)
                    (x1, y1), (x2, y2) = transfer["bias_line"]
                    self.assertLess(min(x1, x2) - 1e-6, q["vgsq_v"])
                    self.assertGreater(max(x1, x2) + 1e-6, q["vgsq_v"])
                    # Collinearity: Q lies on the drawn bias-line segment.
                    t = (q["vgsq_v"] - x1) / (x2 - x1)
                    self.assertGreaterEqual(t, -1e-6)
                    self.assertLessEqual(t, 1 + 1e-6)
                    self.assertAlmostEqual(q["idq_ma"], y1 + t * (y2 - y1), places=5)

    def test_q_point_lies_on_dc_drain_load_line(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                result = run_case(case_id)
                q = result["qpoint"]
                p = result["params"]
                load = result["graphs"]["load"]
                self.assertEqual(len(load["load_line"]), 2)
                self.assertAlmostEqual(load["load_line"][0][0], 0.0, places=9)
                self.assertAlmostEqual(
                    load["load_line"][0][1], p["vdd"] / (p["rd"] + p["rs"]), places=9
                )
                self.assertAlmostEqual(load["load_line"][1][0], p["vdd"], places=9)
                self.assertAlmostEqual(load["load_line"][1][1], 0.0, places=9)
                self.assertAlmostEqual(
                    q["idq_ma"], (p["vdd"] - q["vdsq_v"]) / (p["rd"] + p["rs"]), places=6
                )
                self.assertEqual(load["x_domain"], [0.0, p["vdd"]])

    def test_jfet_positive_vgs_and_cutoff_regions(self):
        ee02 = run_case("EE02")["graphs"]["transfer"]
        self.assertEqual(ee02["x_domain"], [-4.0, 0.0])
        self.assertIsNone(ee02["invalid_region"])
        self.assertIsNone(ee02["cutoff_region"])  # cutoff starts at the left domain edge
        # When the bias goes below VP, the cutoff band is visible on the graph.
        cutoff = analyze("jfet", "fixed", dict(CASES["EE01"]["params"], vg=-5.0))
        region = cutoff["graphs"]["transfer"]["cutoff_region"]
        self.assertIsNotNone(region)
        self.assertAlmostEqual(region["x_from"], -5.0)
        self.assertAlmostEqual(region["x_to"], -4.0)
        # When positive VGS is actually entered, the graph shows it as invalid.
        limit = analyze("jfet", "fixed", dict(CASES["EE01"]["params"], vg=1.0))
        transfer = limit["graphs"]["transfer"]
        self.assertGreater(transfer["x_domain"][1], 0.0)
        self.assertIsNotNone(transfer["invalid_region"])
        self.assertAlmostEqual(transfer["invalid_region"]["x_from"], 0.0)

    def test_equations_include_substitutions_for_each_case(self):
        for case_id in CASES:
            with self.subTest(case=case_id):
                result = run_case(case_id)
                eq = result["equations"]
                self.assertIn("ID", eq["device"])
                self.assertEqual(len(eq["steps"]), 5)
                labels = [s["label"] for s in eq["steps"]]
                self.assertEqual(
                    labels,
                    ["Device model", "Bias relation", "Device current", "Node voltages", "Operating region"],
                )
                joined = " ".join(s["text"] for s in eq["steps"])
                self.assertIn("VDS", joined)
                self.assertIn("PASS", joined)
                q = result["qpoint"]
                self.assertIn(f"{q['idq_ma']:.3f}", joined)
                self.assertIn(f"{q['vgsq_v']:.3f}", joined)

    def test_units_and_reference_are_reported(self):
        result = run_case("EE02")
        units = result["units"]
        self.assertEqual(units["current"], "mA")
        self.assertEqual(units["resistance"], "kOhm")
        self.assertEqual(units["voltage"], "V")
        self.assertEqual(units["K"], "mA/V^2")
        self.assertIn("ground", units["reference"])
        self.assertIn("mA x kOhm = V", units["reference"])

    def test_cutoff_and_model_limit_explanations_are_not_just_pass(self):
        cutoff = analyze("emosfet", "fixed", dict(CASES["EE07"]["params"], vg=1.5))
        joined = " ".join(s["text"] for s in cutoff["equations"]["steps"])
        self.assertIn("Cutoff", joined)
        self.assertNotIn("PASS", joined)
        limit = analyze("jfet", "fixed", dict(CASES["EE01"]["params"], vg=1.0))
        joined = " ".join(s["text"] for s in limit["equations"]["steps"])
        self.assertIn("No valid physical Q-point", joined)
        self.assertNotIn("PASS", joined)


class TestSensitivity(unittest.TestCase):
    def test_gate_resistor_does_not_change_q_point(self):
        base = run_case("EE02")
        changed = analyze("jfet", "self", dict(CASES["EE02"]["params"], rg=500.0))
        for key in ("idq_ma", "vgsq_v", "vdsq_v", "vg_v", "vs_v", "vd_v"):
            self.assertAlmostEqual(base["qpoint"][key], changed["qpoint"][key], places=12)
        self.assertEqual(changed["qpoint"]["gate_resistor_kohm"], 500.0)

    def test_raising_vdd_keeps_self_bias_current_and_raises_vds(self):
        base = run_case("EE02")["qpoint"]
        higher = analyze("jfet", "self", dict(CASES["EE02"]["params"], vdd=20.0))["qpoint"]
        self.assertAlmostEqual(base["idq_ma"], higher["idq_ma"], places=9)
        self.assertAlmostEqual(base["vgsq_v"], higher["vgsq_v"], places=9)
        self.assertGreater(higher["vdsq_v"], base["vdsq_v"])

    def test_lowering_source_resistor_raises_current_and_makes_vgs_less_negative(self):
        base = run_case("EE02")["qpoint"]
        lower = analyze("jfet", "self", dict(CASES["EE02"]["params"], rs=0.5))["qpoint"]
        self.assertGreater(lower["idq_ma"], base["idq_ma"])
        self.assertGreater(lower["vgsq_v"], base["vgsq_v"])

    def test_emosfet_fixed_gate_voltage_and_device_parameters(self):
        base = run_case("EE07")["qpoint"]
        lower_vg = analyze("emosfet", "fixed", dict(CASES["EE07"]["params"], vg=3.0))["qpoint"]
        self.assertLess(lower_vg["idq_ma"], base["idq_ma"])
        higher_vt = analyze("emosfet", "fixed", dict(CASES["EE07"]["params"], vt=3.0))["qpoint"]
        self.assertLess(higher_vt["idq_ma"], base["idq_ma"])
        higher_k = analyze("emosfet", "fixed", dict(CASES["EE07"]["params"], k=2.0))["qpoint"]
        self.assertGreater(higher_k["idq_ma"], base["idq_ma"])

    def test_divider_ratio_changes_gate_voltage_and_q_point(self):
        base = run_case("EE03")
        p = dict(CASES["EE03"]["params"], r2=200.0)
        changed = analyze("jfet", "divider", p)
        self.assertAlmostEqual(changed["qpoint"]["vg_v"], 15.0 * 200.0 / 600.0, places=9)
        self.assertNotAlmostEqual(changed["qpoint"]["idq_ma"], base["qpoint"]["idq_ma"], places=4)

    def test_parameter_sweep_preserves_identities_and_region_flag(self):
        for rs in (0.25, 0.5, 1.0, 2.0, 4.0):
            for vdd in (6.0, 10.0, 15.0, 24.0):
                with self.subTest(rs=rs, vdd=vdd):
                    p = dict(CASES["EE02"]["params"], rs=rs, vdd=vdd)
                    result = analyze("jfet", "self", p)
                    self.assertIn(result["status"], {"SATURATION", "WARNING"})
                    q = result["qpoint"]
                    self.assertTrue(0.0 < q["idq_ma"] < p["idss"])
                    self.assertTrue(p["vp"] < q["vgsq_v"] < 0.0)
                    self.assertAlmostEqual(q["vgsq_v"], -q["idq_ma"] * rs, places=7)
                    self.assertAlmostEqual(
                        q["vdsq_v"], vdd - q["idq_ma"] * (p["rd"] + rs), places=7
                    )
                    expected_ok = q["vdsq_v"] >= q["vgsq_v"] - p["vp"] - 1e-9
                    self.assertEqual(result["status"], "SATURATION" if expected_ok else "WARNING")


class TestValidation(unittest.TestCase):
    def test_missing_required_parameter_raises(self):
        p = dict(CASES["EE02"]["params"])
        del p["idss"]
        with self.assertRaises(ParameterError):
            analyze("jfet", "self", p)

    def test_non_numeric_and_non_finite_parameters_raise(self):
        base = CASES["EE02"]["params"]
        for bad in ("8", None, True, float("nan"), float("inf")):
            with self.subTest(bad=bad):
                p = dict(base, idss=bad)
                with self.assertRaises(ParameterError):
                    analyze("jfet", "self", p)

    def test_positive_limits_are_enforced(self):
        base = CASES["EE02"]["params"]
        for key in ("vdd", "rd", "rs", "rg", "idss"):
            for bad in (0.0, -1.0):
                with self.subTest(key=key, bad=bad):
                    with self.assertRaises(ParameterError):
                        analyze("jfet", "self", dict(base, **{key: bad}))

    def test_negative_vp_and_positive_vt_k_are_enforced(self):
        for vp in (0.0, 4.0):
            with self.assertRaises(ParameterError):
                analyze("jfet", "self", dict(CASES["EE02"]["params"], vp=vp))
        for key in ("vt", "k"):
            for bad in (0.0, -1.0):
                with self.assertRaises(ParameterError):
                    analyze("emosfet", "fixed", dict(CASES["EE07"]["params"], **{key: bad}))

    def test_fixed_and_feedback_require_grounded_source(self):
        with self.assertRaises(ParameterError):
            analyze("jfet", "fixed", dict(CASES["EE01"]["params"], rs=1.0))
        with self.assertRaises(ParameterError):
            analyze("emosfet", "feedback", dict(CASES["EE09"]["params"], rs=1.0))
        for bad in ("x", None, True):
            with self.subTest(bad=bad):
                with self.assertRaises(ParameterError):
                    analyze("jfet", "fixed", dict(CASES["EE01"]["params"], rs=bad))

    def test_explicit_rs_zero_is_allowed_for_fixed_and_feedback(self):
        r1 = analyze("jfet", "fixed", dict(CASES["EE01"]["params"], rs=0.0))
        r2 = analyze("emosfet", "feedback", dict(CASES["EE09"]["params"], rs=0.0))
        self.assertEqual(r1["status"], "SATURATION")
        self.assertEqual(r2["status"], "SATURATION")

    def test_divider_requires_positive_resistors(self):
        for key in ("r1", "r2"):
            for bad in (0.0, -10.0):
                with self.subTest(key=key, bad=bad):
                    with self.assertRaises(ParameterError):
                        analyze("jfet", "divider", dict(CASES["EE03"]["params"], **{key: bad}))

    def test_unsupported_device_bias_combinations_are_rejected(self):
        for device, bias in (
            ("jfet", "feedback"),
            ("dmosfet", "feedback"),
            ("emosfet", "self"),
        ):
            with self.subTest(device=device, bias=bias):
                params = CASES["EE07"]["params"] if device == "emosfet" else CASES["EE02"]["params"]
                with self.assertRaises(ParameterError):
                    analyze(device, bias, params)

    def test_unknown_names_and_non_dict_params_are_rejected(self):
        base = CASES["EE02"]["params"]
        with self.assertRaises(ParameterError):
            analyze("bjt", "self", base)
        with self.assertRaises(ParameterError):
            analyze("jfet", "mirror", base)
        with self.assertRaises(ParameterError):
            analyze("jfet", "self", [])

    def test_rg_is_optional_with_default(self):
        p = dict(CASES["EE02"]["params"])
        del p["rg"]
        result = analyze("jfet", "self", p)
        self.assertEqual(result["status"], "SATURATION")
        self.assertEqual(result["qpoint"]["gate_resistor_kohm"], 1000.0)

    def test_inputs_are_not_mutated(self):
        p = copy.deepcopy(CASES["EE03"]["params"])
        before = copy.deepcopy(p)
        analyze("jfet", "divider", p)
        self.assertEqual(p, before)


if __name__ == "__main__":
    unittest.main()
