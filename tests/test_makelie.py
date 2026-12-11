import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from makelie import analyze

def rules(text, files=(), dirs=()):
    d = tempfile.mkdtemp()
    for f in files: open(os.path.join(d, f), "w").close()
    for x in dirs: os.mkdir(os.path.join(d, x))
    return [f["rule"] for f in analyze(text, d)]

class T(unittest.TestCase):
    def test_phony_missing(self):
        self.assertIn("phony-missing", rules("test:\n\tpytest\n", dirs=["test"]))
    def test_phony_ok(self):
        self.assertNotIn("phony-missing", rules(".PHONY: test\ntest:\n\tpytest\n", dirs=["test"]))
    def test_prereq_ok(self):
        self.assertNotIn("phony-missing", rules("build: src\n\tcc\n", files=["build"]))
    def test_cd_lost(self):
        self.assertIn("cd-lost", rules("a:\n\tcd sub\n\tmake\n"))
    def test_cd_oneshell(self):
        self.assertNotIn("cd-lost", rules(".ONESHELL:\na:\n\tcd sub\n\tmake\n"))
    def test_shell_var(self):
        self.assertIn("shell-var", rules("a:\n\techo $HOME\n"))
    def test_shell_var_escaped(self):
        self.assertNotIn("shell-var", rules("a:\n\techo $$HOME $@ $(X)\n"))
    def test_dup(self):
        self.assertIn("dup-recipe", rules("a:\n\techo 1\na:\n\techo 2\n"))
    def test_phony_undefined(self):
        self.assertIn("phony-undefined", rules(".PHONY: ghost\na:\n\techo\n"))
    def test_clean(self):
        self.assertEqual(rules(".PHONY: a\na:\n\techo hi\n"), [])

if __name__ == "__main__":
    unittest.main()
