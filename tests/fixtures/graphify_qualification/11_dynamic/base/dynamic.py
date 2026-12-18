def leaf(value):
    return value

def dynamic(obj, name, value):
    return getattr(obj, name)(value)

def patch(obj, callback):
    obj.action = callback

def invoke(obj, value):
    return obj.action(value)
