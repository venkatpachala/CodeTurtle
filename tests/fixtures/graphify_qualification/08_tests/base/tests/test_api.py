from lib.api import leaf as subject

def test_leaf():
    assert subject(1) == 1
