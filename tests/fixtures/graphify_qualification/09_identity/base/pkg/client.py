from .a import leaf as left_call
from .b import leaf as right_call

def left(value):
    return left_call(value)

def right(value):
    return right_call(value)
