"""Finding of the Scan 16 audit: the scanner crashed on a comparison of two constants."""
import pytest
from falsework.analyzer import analyze_source
rules = lambda src: {f.rule for f in analyze_source(src)}

@pytest.mark.parametrize("src", ["def test_a():\n  assert 1 == 1", "def test_a():\n  assert 'x' == 'x'",
                                 "def test_a():\n  assert 1 <= 1", "def test_a():\n  assert 2 >= 2",
                                 "def test_a():\n  assert None is None"])
def test_constant_comparison_is_reported(src): assert "tautological_assert" in rules(src)

@pytest.mark.parametrize("src", ["def test_a():\n  assert 1 == 2", "def test_a():\n  assert g() == 1"])
def test_real_comparison_is_not_reported(src): assert "tautological_assert" not in rules(src)
