def leaf(value):
    return value + 1

def caller(value):
    first = leaf(value)
    return leaf(first)
