from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# shortcut: counters are per process, use a shared storage_uri (e.g. redis) when running several workers
limiter = Limiter(get_remote_address, storage_uri="memory://")
