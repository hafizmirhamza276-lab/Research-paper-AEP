"""N5 agent-in-the-loop evaluation: arms 1-3, task T1-REFUND, faults F1-F3.

Phase 63 implementation. Design: docs/39-agent-in-the-loop-design.md.
Amendment: docs/40-roadmap-amendment-5-llm-evaluation.md.

This package contains NO aep_core imports in its __init__; every sub-module
imports what it needs directly so the import graph stays explicit.
"""
