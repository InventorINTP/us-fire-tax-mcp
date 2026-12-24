import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import pytest  # noqa: E402

from us_fire_tax_mcp.registry import call_tool  # noqa: E402


@pytest.fixture(scope="session")
def root() -> pathlib.Path:
    return ROOT


@pytest.fixture
def call():
    """Call a tool through the same validated path the MCP server uses."""
    def _call(name: str, arguments: dict | None = None) -> dict:
        return call_tool(name, arguments or {})
    return _call
