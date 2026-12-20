"""Imported by the server's forkserver, so that each query process starts with everything already loaded."""

from . import engine  # noqa: F401
from . import geo

geo.warm()
