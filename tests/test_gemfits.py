"""Tests of the gem-fits program. Each test runs a changed copy of the Aqueous-Al example.

Set GEMFITS to the path of the gem-fits program.
"""
import csv
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROJECT = REPO / "Resources" / "projects" / "Aqueous-Al"
TASK = "002Run-Test-fit.json"
GEMFITS = os.environ.get("GEMFITS", "")


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.reader(f))


def set_g0(task, species, value):
    for phase in task["ParToOpt"]:
        for entry in phase["G0"]:
            if entry["DCN"] == species:
                entry["IV"] = value
                return
    raise KeyError(species)


def pmc(task):
    """Interaction parameters of the aqueous phase, by name."""
    return {p["IPCN"]: p for group in task["ParToOpt"][0]["PMc"] for p in group["IPCs"]}


def link(task, name, source, coef):
    pmc(task)[name].update(PType="L", LICs=[source], LCoef=[coef])


def evaluate_once(task):
    """No fit: calculate one time with the initial values."""
    task["OptSet"]["MaxLoops"] = 1


def nested_only(task):
    """No OFUN. The amount of HCl is adjusted to the measured pH of each sample."""
    del task["DataTarget"]["OFUN"]
    nfun = task["DataTarget"]["NFUN"][0]
    del nfun["Tformula"], nfun["Telem"]
    task["NFunParToOpt"] = {"bIC": [
        {"ICN": "Cl", "PType": "F", "NFndx": 0, "IV": 0.011, "UB": 4, "LB": 1e-5},
        {"ICN": "H", "PType": "L", "NFndx": 0, "IV": 44.5, "LICs": ["Cl"], "LCoef": [1]}]}


@unittest.skipUnless(GEMFITS, "GEMFITS is not set")
class GemFitsTest(unittest.TestCase):

    def run_task(self, change):
        """Runs a copy of the example with the changes; returns the exit code, the screen text and the output folder."""
        tmp = Path(tempfile.mkdtemp(prefix="gemfits-test-"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        project = tmp / PROJECT.name
        shutil.copytree(PROJECT, project)
        work = project / "work"
        shutil.rmtree(work / "output", ignore_errors=True)
        (work / "output").mkdir()
        task = json.loads((work / TASK).read_text())
        change(task)
        (work / TASK).write_text(json.dumps(task, indent=1))
        run = subprocess.run([GEMFITS, "-run", "1", "./" + TASK], cwd=work, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        return run.returncode, run.stdout, work / "output"

    def run_ok(self, change):
        code, text, output = self.run_task(change)
        self.assertEqual(code, 0, text[-2000:])
        return output

    def log_al(self, change):
        """Calculated log molality of Al of all samples (101 C)."""
        def full_change(task):
            evaluate_once(task)
            change(task)
        rows = read_csv(self.run_ok(full_change) / "fit-results.csv")
        column = rows[0].index("aq_gen.Al.calc")
        values = [float(r[column]) for r in rows[1:]]
        self.assertGreater(len(values), 50)
        return values

    def nested(self, change):
        """All numbers of the output of a task with only nested functions."""
        def full_change(task):
            nested_only(task)
            change(task)
        values = []
        for row in read_csv(self.run_ok(full_change) / "fit-inverse-results.csv")[1:]:
            for cell in row:
                try:
                    values.append(float(cell))
                except ValueError:
                    pass
        self.assertGreater(len(values), 50)
        return values

    @staticmethod
    def max_difference(a, b):
        assert len(a) == len(b)
        return max(abs(x - y) for x, y in zip(a, b))

    # --- G0 at T,P other than 25 C, 1 bar

    def test_positive_g0_switches_a_species_off(self):
        # NaCl@ has G0 = -383 kJ/mol. Both new values are high enough to remove it.
        positive = self.log_al(lambda t: set_g0(t, "NaCl@", 1e6))
        negative = self.log_al(lambda t: set_g0(t, "NaCl@", -1000))
        self.assertLess(self.max_difference(positive, negative), 0.002)

    def test_sign_of_g0_has_an_effect(self):
        # G0 of H+ is 0 by convention. This is a test of the code, not a real case.
        plus = self.log_al(lambda t: set_g0(t, "H+", 5000))
        minus = self.log_al(lambda t: set_g0(t, "H+", -5000))
        self.assertGreater(self.max_difference(plus, minus), 0.1)

    # --- Linked (L-type) interaction parameters
    # [0|0] b_gamma, [0|1] a0, [0|2] neutral species, [0|3] water, [1|0] T function of b_gamma.
    # The major salt of the samples (NaCl) sets b_gamma, a0 and the T function (to 1).

    def test_linked_parameter_follows_the_value_of_the_experiment(self):
        def linked(task):
            pmc(task)["aq_gen[1|0]"]["IV"] = 0
            link(task, "aq_gen[0|2]", "aq_gen[1|0]", 1)

        def fixed(value):
            def change(task):
                pmc(task)["aq_gen[1|0]"]["IV"] = 0
                pmc(task)["aq_gen[0|2]"]["IV"] = value
            return change

        result = self.nested(linked)
        self.assertLess(self.max_difference(result, self.nested(fixed(1))), 1e-8)
        # the old value of the source must give another result, else the test shows nothing
        self.assertGreater(self.max_difference(result, self.nested(fixed(0))), 1e-6)

    def test_value_of_the_experiment_replaces_a_linked_value(self):
        result = self.nested(lambda t: link(t, "aq_gen[0|1]", "aq_gen[0|0]", 100))
        self.assertLess(self.max_difference(result, self.nested(lambda t: None)), 1e-8)

    def test_parameter_at_a_wrong_position_stops_the_run(self):
        def swap(task):
            evaluate_once(task)
            p = pmc(task)
            a, b = p["aq_gen[0|0]"], p["aq_gen[0|1]"]
            a["IPCN"], b["IPCN"] = b["IPCN"], a["IPCN"]
        code, text, _ = self.run_task(swap)
        self.assertNotEqual(code, 0)
        self.assertIn("is at the position of", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
