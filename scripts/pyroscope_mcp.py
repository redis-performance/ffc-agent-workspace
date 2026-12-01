#!/usr/bin/env python3
"""Read-only MCP server over this workspace's Pyroscope profiles (scripts/pyroscope.py).

Started by scripts/mcp-serve.sh pyroscope. It never pushes: pushing is a deliberate step after the
timed runs (scripts/pyroscope.py push). When no server is configured, every tool says so and how
to configure one, instead of failing to start.
"""
from __future__ import annotations

import importlib.util
import os

from mcp.server.fastmcp import FastMCP

_spec = importlib.util.spec_from_file_location(
    'pyroscope_cli', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pyroscope.py'))
pyro = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pyro)

mcp = FastMCP('pyroscope')


def guarded(fn, *args):
    try:
        return fn(*args)
    except (RuntimeError, ValueError, OSError) as e:
        return {'error': str(e)}


@mcp.tool()
def pyroscope_status() -> dict:
    """Whether a Pyroscope server is configured and reachable, the tenant and service, and the label names in use."""
    return guarded(pyro.op_status)


@mcp.tool()
def pyroscope_labels(name: str = '', where: str = '', days: float = 30) -> dict:
    """List label names, or the values of one label `name`, for this workspace's profiles.

    `where` narrows by matchers, e.g. 'variant=baseline,platform=arm64-neoverse-v2'.
    """
    out = guarded(pyro.op_labels, name or None, where, days)
    return out if isinstance(out, dict) else {'names': out}


@mcp.tool()
def pyroscope_top(selector: str, n: int = 25, days: float = 30) -> dict:
    """Rank functions by self time for the profiles matching `selector`.

    `selector` is comma-separated matchers (k=v, k=~regex, k!=v), e.g. 'git=1a2b3c4,row=write'.
    Series that match are added together, so name enough labels to select one capture.
    Shares are of sampled CPU time: attribution, not a timing result and not TMA.
    """
    return guarded(pyro.op_top, selector, n, days)


@mcp.tool()
def pyroscope_diff(a: str, b: str, n: int = 25, days: float = 30) -> dict:
    """Compare self-time shares between two selectors (b minus a, in percentage points)."""
    return guarded(pyro.op_diff, a, b, n, days)


if __name__ == '__main__':
    mcp.run()
