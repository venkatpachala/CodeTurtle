def leaf(value):
    return value

def caller(value):
    first = leaf(value)
    return leaf(first)
