def add(a,b):
    return a+b

def test_add():
    assert add(2,3) == 5

def test_raises():
    try:
        1/0
    except ZeroDivisionError as e:
        assert "division" in str(e)
