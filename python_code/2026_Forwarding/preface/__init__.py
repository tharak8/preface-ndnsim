"""PreFACE simulator: energy-constrained cross-layer retrieval, with oracle and
online-learned parameter estimation.

This package is a faithful, testable port of the algorithms in
MACLaRN_forwarding.ipynb / MACLaRN_caching2.ipynb (the canonical notebooks —
see the "reset_state"/"forward_step" family there), restructured around an
explicit SimConfig + World + SimState instead of module-level globals, so
that estimators and policies can be unit tested and driven from a CLI.
"""
