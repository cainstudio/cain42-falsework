from falsework.analyzer import analyze_source


def test_detects_tautological_assert():
    src = """
def test_x():
    assert True
"""
    f = analyze_source(src)
    assert any(x.rule == "tautological_assert" for x in f)


def test_detects_empty_test():
    src = """
def test_x():
    pass
"""
    f = analyze_source(src)
    assert any(x.rule == "empty_test" for x in f)


def test_detects_no_assertion():
    src = """
def test_x():
    x = 2 + 2
    print(x)
"""
    f = analyze_source(src)
    assert any(x.rule == "no_assertion" for x in f)


def test_good_test_has_no_high_findings():
    src = """
def test_x():
    assert 2 + 2 == 4
"""
    f = analyze_source(src)
    assert not any(x.severity == "high" for x in f)


def test_detects_swallowed_exception():
    src = """
def test_x():
    try:
        1/0
    except Exception:
        pass
"""
    f = analyze_source(src)
    assert any(x.rule == "swallowed_exception" for x in f)
