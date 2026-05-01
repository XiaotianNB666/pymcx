from . import logger

not_implemented_func_cache = set()

def not_implemented(func):
    def wrapper(*args, **kwargs):
        global not_implemented_func_cache
        if not func in not_implemented_func_cache:
            logger.warning(
f"""{func.__name__} is not implemented."""
            )
            not_implemented_func_cache.add(func)
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logger.error(
f"""{func.__name__} is not implemented:
    arg: {args}
    kwargs: {kwargs}
exception:
""", exc_info=e
            )
    return wrapper
