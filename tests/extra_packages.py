"""Import this first in a test of the roster's importer. That needs two packages which the rest of the project does
without; where they are missing, the module's tests are skipped."""
import unittest

try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
except ImportError as error:
    raise unittest.SkipTest(f"needs numpy and Pillow: {error}")
