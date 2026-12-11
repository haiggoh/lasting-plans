#!/usr/bin/env python3
"""lasting-plans — Python CLI entry. bin/lasting-plans (sh door wrapper) execs this file;
it is also what bin/lp-door runs. See --help."""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lib"))

from lasting_plans.cli import main  # noqa: E402

sys.exit(main())
