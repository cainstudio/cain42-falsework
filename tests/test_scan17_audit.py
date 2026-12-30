"""Finding of the Scan 17 audit: the README said that assertions comparing two constants are reported; many were not."""
import pytest
from falsework.analyzer import analyze_source
rules = lambda line: {f.rule for f in analyze_source("def test_a(self):\n  " + line)}

@pytest.mark.parametrize("line", ["assert 2 > 1", "assert 1 != 2", "assert 1 < 2 < 3", "assert 'a' in 'abc'", "assert 1 not in (2, 3)", "assert 1 is not None",
    "assert -1 < 0", "assert not False", "assert (1, 2) == (1, 2)", "self.assertNotEqual(1, 2)", "self.assertGreater(2, 1)", "self.assertIn(1, [1])",
    "self.assertIsNone(None)", "self.assertFalse(0)"])
def test_always_true_is_reported(line): assert "tautological_assert" in rules(line)

@pytest.mark.parametrize("line", ["assert 1 > 2", "assert 'a' > 1", "assert f(1) > 1", "assert 1 < f() < 3", "assert f() in (1, 2)", "self.assertGreater(f(), 1)", "self.assertEqual(1, 2)"])
def test_can_fail_is_not_reported(line): assert "tautological_assert" not in rules(line)

def test_nothing_of_the_scanned_file_is_run(tmp_path):
    rules(f"assert open({str(tmp_path / 'x')!r}, 'w')"); assert not (tmp_path / "x").exists()
def test_known_limit_arithmetic(): assert "tautological_assert" not in rules("assert 1 + 1 == 2")
