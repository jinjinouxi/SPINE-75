"""Layer 0: Pure Specifications (Single Source of Truth).

Strict architectural rule:
  - Zero file I/O at import time.
  - Zero third-party CAD / KiCad / rendering library imports (pure Python stdlib only).
  - Never imports anything from `domains` or `build`.
"""
