"""Tests of the gem-fits program. Each test runs a changed copy of the Aqueous-Al example.

Set GEMFITS to the path of the gem-fits program. The tests that change the experiments also need
EJDB_RECORDS, the path of the ejdb_records program of this folder.
"""
import csv
import json
import math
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
EJDB_RECORDS = os.environ.get("EJDB_RECORDS", "")


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.reader(f))


def dump_records(db):
    text = subprocess.run([EJDB_RECORDS, "dump", str(db), "experiments"], check=True, stdout=subprocess.PIPE).stdout
    return [json.loads(line) for line in text.decode("utf-8").split("\n") if line]


def put_records(db, records):
    text = "".join(json.dumps(r) + "\n" for r in records)
    subprocess.run([EJDB_RECORDS, "put", str(db), "experiments"], check=True, input=text.encode("utf-8"))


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


def nested_with_titration(task):
    """No OFUN. NaOH or HCl is added until each sample has its measured pH."""
    del task["DataTarget"]["OFUN"]


def nested_only(task):
    """No OFUN and no choice of acid or base: the amount of HCl is adjusted to the measured pH of each sample."""
    del task["DataTarget"]["OFUN"]
    nfun = task["DataTarget"]["NFUN"][0]
    del nfun["Tformula"], nfun["Telem"]
    task["NFunParToOpt"] = {"bIC": [
        {"ICN": "Cl", "PType": "F", "NFndx": 0, "IV": 0.011, "UB": 4, "LB": 1e-5},
        {"ICN": "H", "PType": "L", "NFndx": 0, "IV": 44.5, "LICs": ["Cl"], "LCoef": [1]}]}


@unittest.skipUnless(EJDB_RECORDS, "EJDB_RECORDS is not set")
class EjdbRecordsTest(unittest.TestCase):

    def test_records_do_not_change(self):
        record = {"small": 1e-7, "tenth": 0.1, "digits": 1.2345678901234567, "large": -1.5e+30, "whole": 5.0, "int": 7,
                  "text": 'a "quoted" \\ text\nline 2, 25 \u00b0C', "flag": True, "none": None,
                  "list": [1e-12, {"x": 2.5}], "empty": []}
        with tempfile.TemporaryDirectory(prefix="gemfits-test-") as tmp:
            put_records(Path(tmp) / "db", [record])
            (result,) = dump_records(Path(tmp) / "db")
        result.pop("_id")
        self.assertEqual(result, record)
        self.assertIsInstance(result["whole"], float)


@unittest.skipUnless(GEMFITS, "GEMFITS is not set")
class GemFitsTest(unittest.TestCase):

    activity_model = None  # values that are added to the aqueous phase of all experiments

    def add_activity_model(self, project):
        """Writes a database that has the activity model values in each experiment."""
        db = project / "EJDB" / "bhm"
        records = dump_records(db)
        self.assertGreater(len(records), 50)
        for record in records:
            record.pop("_id", None)
            phases = [p for p in record["expphases"] if p["phase"] == "aq_gen"]
            self.assertEqual(len(phases), 1)
            phases[0]["activity_model"] = self.activity_model
        new = project / "EJDB" / "changed"
        put_records(new, records)
        return "../EJDB/changed"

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
        if self.activity_model is not None:
            task["DBPath"] = self.add_activity_model(project)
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
        return self.numbers(self.run_ok(full_change) / "fit-inverse-results.csv")

    def numbers(self, path):
        """All numbers of a CSV file."""
        values = []
        for row in read_csv(path)[1:]:
            for cell in row:
                try:
                    values.append(float(cell))
                except ValueError:
                    pass
        self.assertGreater(len(values), 50)
        return values

    def max_difference(self, a, b):
        self.assertEqual(len(a), len(b))
        self.assertTrue(all(map(math.isfinite, a + b)), "a result is not a finite number")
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

    def test_linked_value_replaces_the_value_of_the_major_salt(self):
        # NaCl gives b_gamma = 0.064 and a0 = 3.72 = 58.125 x 0.064
        salt = self.nested(lambda t: None)
        same = self.nested(lambda t: link(t, "aq_gen[0|1]", "aq_gen[0|0]", 58.125))
        other = self.nested(lambda t: link(t, "aq_gen[0|1]", "aq_gen[0|0]", 100))
        self.assertLess(self.max_difference(salt, same), 1e-8)
        self.assertGreater(self.max_difference(salt, other), 1e-6)

    def test_parameter_at_a_wrong_position_stops_the_run(self):
        def swap(task):
            evaluate_once(task)
            p = pmc(task)
            a, b = p["aq_gen[0|0]"], p["aq_gen[0|1]"]
            a["IPCN"], b["IPCN"] = b["IPCN"], a["IPCN"]
        code, text, _ = self.run_task(swap)
        self.assertNotEqual(code, 0)
        self.assertIn("is at the position of", text)

    # --- Tasks with only nested functions

    def test_nested_ph_titration_without_ofun(self):
        rows = read_csv(self.run_ok(nested_with_titration) / "fit-inverse-results.csv")
        measured, computed = rows[0].index("measured"), rows[0].index("computed")
        rows = [r for r in rows[1:] if len(r) > computed and r[2] == "pH"]
        self.assertGreater(len(rows), 50)
        self.assertLess(self.max_difference([float(r[measured]) for r in rows], [float(r[computed]) for r in rows]), 0.01)

    # --- Values of the activity model that are given with the experiment (activity_model)
    # They replace fitted and linked values in all tasks.

    def constant_b_gamma(self, change):
        """b_gamma does not change with T, so the value of [0|0] is used directly."""
        def full_change(task):
            pmc(task)["aq_gen[1|0]"]["IV"] = 0
            change(task)
        return full_change

    @unittest.skipUnless(EJDB_RECORDS, "EJDB_RECORDS is not set")
    def test_experiment_replaces_a_fitted_value(self):
        def fitted(value):
            def change(task):
                task["OptSet"]["DoWhat"] = 2  # no sensitivities: the fitted value has no effect here
                pmc(task)["aq_gen[0|0]"].update(PType="F", IV=value, LB=0.001, UB=1)
            return self.constant_b_gamma(change)
        self.activity_model = {"b_gamma": 0.2}
        a, b = self.log_al(fitted(0.05)), self.log_al(fitted(0.2))
        self.assertLess(self.max_difference(a, b), 1e-8)
        self.activity_model = {"b_gamma": 0.05}
        self.assertGreater(self.max_difference(a, self.log_al(fitted(0.05))), 1e-4)

    @unittest.skipUnless(EJDB_RECORDS, "EJDB_RECORDS is not set")
    def test_experiment_replaces_a_linked_value(self):
        linked = self.constant_b_gamma(lambda t: link(t, "aq_gen[0|1]", "aq_gen[0|0]", 100))
        fixed = self.constant_b_gamma(lambda t: None)
        for run in (self.log_al, self.nested):
            with self.subTest(run=run.__name__):
                # the linked a0 follows the b_gamma of the experiment
                self.activity_model = {"b_gamma": 0.05}
                follows = run(linked)
                self.activity_model = {"b_gamma": 0.05, "a0": 5}
                self.assertLess(self.max_difference(follows, run(fixed)), 1e-8)
                # the a0 of the experiment replaces the linked a0
                self.activity_model = {"b_gamma": 0.05, "a0": 3}
                wins = run(linked)
                self.assertLess(self.max_difference(wins, run(fixed)), 1e-8)
                self.assertGreater(self.max_difference(wins, follows), 1e-6)

    # --- Statistics

    def correlations(self, change):
        """Runs with statistics; returns the screen text and the correlation coefficients of the fitted parameters."""
        def full_change(task):
            evaluate_once(task)
            change(task)
        code, text, output = self.run_task(full_change)
        self.assertEqual(code, 0, text[-2000:])
        self.assertGreater(len(read_csv(output / "fit-results.csv")), 50)
        rows = read_csv(output / "fit-params.csv")
        columns = [i for i, name in enumerate(rows[0]) if name.startswith("correl.coef.")]
        return text, {r[2]: [r[i] for i in columns] for r in rows[1:] if r[0] == "F"}

    @unittest.skipUnless(EJDB_RECORDS, "EJDB_RECORDS is not set")
    def test_fitted_parameter_without_effect(self):
        def b_gamma(ptype):
            def change(task):
                pmc(task)["aq_gen[0|0]"].update(PType=ptype, IV=0.05, LB=0.001, UB=1)
            return self.constant_b_gamma(change)
        self.activity_model = {"b_gamma": 0.2}  # replaces the fitted value
        _, without = self.correlations(b_gamma("S"))
        text, result = self.correlations(b_gamma("F"))
        self.assertRegex(text, r"without effect on the results.*aq_gen\[0\|0\]")
        self.assertEqual(set(result.pop("aq_gen[0|0]")), {""})
        # the coefficients of the other parameters are the same as without this parameter
        self.assertEqual(len(result), 4)
        for name, row in result.items():
            self.assertEqual(row[-1], "")
            self.assertLess(self.max_difference([float(v) for v in row[:-1]], [float(v) for v in without[name]]), 1e-3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
