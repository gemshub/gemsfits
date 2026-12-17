"""Tests of the ThermoFun folder in the qmake project files. Nothing is compiled.

Set QMAKE to the path of qmake, or have qmake6 or qmake in PATH.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROJECTS = ["gemsfit2/gemsfit2_gems3k_source.pro", "gfshell2/gemsfit-gui.pro", "gfshell2/gemsfit-gui_gems3k_source.pro"]
QMAKE = os.environ.get("QMAKE") or shutil.which("qmake6") or shutil.which("qmake")
LIBRARY = "libThermoFun.dylib" if sys.platform == "darwin" else "libThermoFun.so"


@unittest.skipIf(os.name == "nt", "the paths are for Linux and macOS")
@unittest.skipUnless(QMAKE, "qmake not found")
class QmakeTest(unittest.TestCase):

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="gemsfits-qmake-")).resolve()
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.build = self.root / "build"
        self.build.mkdir()
        # only the project files, with empty GEMS3K and Eigen folders next to them
        for folder in ("gemsfit2", "gfshell2"):
            for pattern in ("*.pro", "*.pri", "*/*.pri"):
                for file in (REPO / folder).glob(pattern):
                    target = self.root / "gemsfits" / file.relative_to(REPO)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(file, target)
        for name in ("GEMS3K/GEMS3K/gems3k.pri", "eigen/Eigen/QR"):
            file = self.root / name
            file.parent.mkdir(parents=True)
            file.touch()

    def thermofun_folder(self, project, *args):
        env = {k: v for k, v in os.environ.items() if k != "THERMOFUN_PREFIX"}
        run = subprocess.run([QMAKE, str(self.root / "gemsfits" / project), f"EIGEN_INCLUDE={self.root / 'eigen'}", *args],
                             cwd=self.build, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        found = re.search(r"ThermoFun from: (.*)", run.stdout)
        self.assertIsNotNone(found, run.stdout[-2000:])
        return found.group(1).strip()

    def check(self, expected, *args):
        for project in PROJECTS:
            with self.subTest(project=project):
                self.assertEqual(self.thermofun_folder(project, *args), str(expected))

    def test_relative_folder_starts_at_the_build_folder(self):
        (self.root / "deps").mkdir()
        self.check(self.root / "deps", "THERMOFUN_PREFIX=../deps")

    def test_symbolic_link_in_a_relative_folder(self):
        (self.root / "other" / "sub").mkdir(parents=True)
        (self.root / "other" / "deps").mkdir()
        (self.build / "link").symlink_to(self.root / "other" / "sub")
        self.check(self.root / "other" / "deps", "THERMOFUN_PREFIX=link/../deps")

    def test_spaces_in_the_folder(self):
        folder = self.root / "two  spaces"
        folder.mkdir()
        (self.build / "link").symlink_to(folder)
        for project in PROJECTS:
            with self.subTest(project=project):
                for file in self.build.glob("Makefile*"):
                    file.unlink()  # of the project before
                self.assertEqual(self.thermofun_folder(project, "THERMOFUN_PREFIX=link"), str(folder))
                flags = [line for file in self.build.glob("Makefile*") for line in file.read_text().splitlines()
                         if line.startswith("LFLAGS")]
                self.assertTrue(flags)
                for line in flags:
                    self.assertIn(f"-Wl,-rpath,{folder}/lib", shlex.split(line))

    def test_library_next_to_the_repository(self):
        install = self.root / "thermofun" / "install-sys"
        (install / "lib").mkdir(parents=True)
        (install / "lib" / LIBRARY).touch()
        self.check(install)

    def test_default_folder(self):
        self.check(Path("/usr/local").resolve())


if __name__ == "__main__":
    unittest.main(verbosity=2)
