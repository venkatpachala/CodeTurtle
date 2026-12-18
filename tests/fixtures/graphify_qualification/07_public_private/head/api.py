def _normalize(value):
    return value + 1

def public(value):
    return _normalize(value)

def entry(value):
    return public(value)
