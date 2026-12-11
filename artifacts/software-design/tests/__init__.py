import logging

# The tests trigger errors on purpose; keep their log output out of the test results.
logging.disable(logging.CRITICAL)
