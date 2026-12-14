"""One critical section for every configured Swiss transaction in this package."""

from functools import wraps
from threading import RLock

# ponytail: serialize Swiss calls per process; use isolated processes if throughput
# becomes limiting. Reentrancy permits natal → astronomy → sunrise helpers.
SWISS_LOCK = RLock()


def swiss_locked(function):
    @wraps(function)
    def locked(*args, **kwargs):
        with SWISS_LOCK:
            return function(*args, **kwargs)
    return locked
