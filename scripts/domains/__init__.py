"""Layer 1: Strictly Independent Domain Generators.

Architectural Firewall Rule (enforced by `python scripts/build.py audit`):
  - Every module in `scripts/domains/` may import ONLY from Layer 0 (`spec.*`)
    and third-party runtime libraries needed for its own domain.
  - NO module in `scripts/domains/` may import another sibling module in `domains.*`.
"""
