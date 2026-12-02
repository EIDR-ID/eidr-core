"""``python -m eidr_core.helpdesk send [--dry-run] | record ID MESSAGE --source NAME``.

Guarded like ``eidr_core.vendor.__main__``: ``tests/test_public_api.py``
imports every module in the package, and an unguarded ``main()`` would run
argparse at import time and exit the test run.
"""
from eidr_core.helpdesk import main

if __name__ == "__main__":
    raise SystemExit(main())
