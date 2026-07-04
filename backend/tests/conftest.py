"""Shared test fixtures.

Every test runs against a MEMORY value for EPRL_JWT_SECRET set here
so nobody needs a real .env to run the suite. The real .env-loading
behaviour is exercised specifically in test_config.py by driving
Settings directly with monkeypatched envs.
"""
import os

# MUST be set before config.py imports at collection time.
os.environ.setdefault("EPRL_JWT_SECRET", "test-secret-" + ("x" * 40))
os.environ.setdefault("EPRL_DB_PASSWORD", "test")
