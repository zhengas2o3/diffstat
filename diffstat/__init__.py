"""Zero-dependency unified diff and git patch summarizer."""

from .core import (
    DiffReport,
    FileDiff,
    HunkInfo,
    group_by_extension,
    parse_unified_diff,
    render_summary,
)

__all__ = [
    "DiffReport",
    "FileDiff",
    "HunkInfo",
    "group_by_extension",
    "parse_unified_diff",
    "render_summary",
]
__version__ = "0.1.0"
