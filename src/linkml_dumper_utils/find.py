from typing import TypeVar, Iterable, Callable


T = TypeVar('T')
def find(iterable: Iterable[T], predicate: Callable[[T], bool]) -> T | None:
    for item in iterable:
        if predicate(item):
            return item
    return None

def find_all(iterable: Iterable[T], predicate: Callable[[T], bool]) -> list[T]:
    result = []
    for item in iterable:
        if predicate(item):
            result.append(item)
    return result
