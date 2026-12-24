"""Tool handlers. Each module exposes TOOL_NAME, TITLE, DESCRIPTION and run(args)."""
from __future__ import annotations

from . import roth_ladder, k401_planner, bridge_sequencer, roth_5year, dca_rebalance

MODULES = [roth_ladder, k401_planner, bridge_sequencer, roth_5year, dca_rebalance]
