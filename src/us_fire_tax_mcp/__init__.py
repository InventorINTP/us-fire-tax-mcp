"""us-fire-tax-mcp: deterministic US FIRE tax calculators as an MCP server.

Brand: ClearLabel Labs. Contact: medireply.team@gmail.com.
Five tools wrap the verified 2026/2027 engines shipped as ClearLabel Labs
workbooks (#1 to #5). Every response carries official source metadata.
"""
from __future__ import annotations

__version__ = "0.1.0"
BRAND = "ClearLabel Labs"
CONTACT = "medireply.team@gmail.com"
SERVER_NAME = "us-fire-tax-mcp"

TOOL_NAMES = [
    "calc_roth_conversion_ladder",
    "calc_401k_paycheck_plan",
    "calc_fire_bridge_sequence",
    "calc_roth_5year_basis",
    "calc_dca_xirr_rebalance",
]
