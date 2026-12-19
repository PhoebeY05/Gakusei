"""Trip cost indices and budget recommendations.

A bundled snapshot of Eurostat-style per-category price-level indices (EU=100)
plus a World Bank overall index for the UK seeds a local cache so the app works
fully offline; ``cost_index.py`` resolves an index through
cache -> optional network fetch -> latest cached -> bundled default (never
raising), and ``service.py`` blends a destination baseline with the user's own
past-trip spend into a per-category budget.
"""
