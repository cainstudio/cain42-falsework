"""Findings of the Scan 15 audit."""
import pytest
from falsework.analyzer import analyze_source
rules=lambda src: {f.rule for f in analyze_source(src)}

@pytest.mark.parametrize("src,rule",[
 ("def test_a(self):\n  self.assertTrue(True)","tautological_assert"),
 ("def test_a(self):\n  self.assertEqual(1, 1)","tautological_assert"),
 ("def test_a():\n  pytest.skip('x')\n  assert g()","always_skipped"),
 ("@unittest.skip('x')\ndef test_a():\n  assert g()","always_skipped"),
 ("@pytest.mark.skip\ndef test_a():\n  assert g()","always_skipped"),
 ("def test_a():\n  assert f()==f()","self_comparison"),
 ("def test_a():\n  try:\n    assert g()\n  except AssertionError:\n    pass","swallowed_exception"),
 ("def test_a():\n  try:\n    assert g()\n  except (ValueError, AssertionError):\n    pass","swallowed_exception")])
def test_reported(src,rule): assert rule in rules(src)

@pytest.mark.parametrize("src",[
 "def test_a(self):\n  self.assertTrue(g())","def test_a(self):\n  self.assertEqual(g(), 1)","def test_a():\n  assert f(1)==f(2)",
 "@pytest.mark.skipif(x, reason='y')\ndef test_a():\n  assert g()","def test_a():\n  if x: pytest.skip('y')\n  assert g()"])
def test_not_reported(src): assert not rules(src)
