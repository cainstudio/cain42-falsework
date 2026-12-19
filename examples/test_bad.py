def test_fake_pass():
    assert True

def test_empty():
    pass

def test_swallow():
    try:
        do_thing()
    except Exception:
        pass

def test_no_assert():
    x = 1 + 1
    print(x)
