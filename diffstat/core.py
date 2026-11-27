"""Core unified diff parser, extension grouping and terminal summary renderer."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import re
from typing import Dict, List, Optional, Tuple

_GIT_DIFF_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$")
_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(.*)$")


@dataclass
class HunkInfo:
    file_path: str
    old_start: int
    new_start: int
    header: str
    added: int = 0
    removed: int = 0

    @property
    def churn(self) -> int:
        return self.added + self.removed

    def to_dict(self) -> dict:
        return {
            "file": self.file_path,
            "old_start": self.old_start,
            "new_start": self.new_start,
            "header": self.header,
            "added": self.added,
            "removed": self.removed,
            "churn": self.churn,
        }


@dataclass
class FileDiff:
    path: str
    old_path: Optional[str] = None
    status: str = "modified"  # added | deleted | renamed | modified
    binary: bool = False
    added: int = 0
    removed: int = 0
    hunks: List[HunkInfo] = field(default_factory=list)

    @property
    def churn(self) -> int:
        return self.added + self.removed

    @property
    def net(self) -> int:
        return self.added - self.removed

    @property
    def extension(self) -> str:
        base = os.path.basename(self.path)
        if "." not in base or base.startswith(".") and base.count(".") == 1:
            return "(no ext)"
        return os.path.splitext(base)[1].lower()

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "old_path": self.old_path,
            "status": self.status,
            "binary": self.binary,
            "extension": self.extension,
            "added": self.added,
            "removed": self.removed,
            "churn": self.churn,
            "net": self.net,
            "hunks": len(self.hunks),
        }


@dataclass
class DiffReport:
    files: List[FileDiff]

    @property
    def total_added(self) -> int:
        return sum(f.added for f in self.files)

    @property
    def total_removed(self) -> int:
        return sum(f.removed for f in self.files)

    @property
    def total_churn(self) -> int:
        return self.total_added + self.total_removed

    @property
    def total_hunks(self) -> int:
        return sum(len(f.hunks) for f in self.files)

    def hotspots(self, limit: int = 10) -> List[HunkInfo]:
        all_hunks = [h for f in self.files for h in f.hunks]
        all_hunks.sort(key=lambda h: (-h.churn, h.file_path, h.new_start))
        return all_hunks[:limit]

    def to_dict(self) -> dict:
        return {
            "files_changed": len(self.files),
            "added": self.total_added,
            "removed": self.total_removed,
            "net": self.total_added - self.total_removed,
            "hunks": self.total_hunks,
            "by_extension": group_by_extension(self),
            "files": [f.to_dict() for f in self.files],
        }


def _clean_diff_path(raw: str) -> str:
    p = raw.strip().split("\t", 1)[0]
    if p.startswith(("a/", "b/")):
        return p[2:]
    return p


def parse_unified_diff(text: str) -> DiffReport:
    """Parse git or standard unified diff text into a structured DiffReport."""
    files: List[FileDiff] = []
    current: Optional[FileDiff] = None
    cur_hunk: Optional[HunkInfo] = None
    in_hunk = False
    pending_old: Optional[str] = None

    for line in text.splitlines():
        m_git = _GIT_DIFF_RE.match(line)
        if m_git:
            old_p, new_p = m_git.group(1), m_git.group(2)
            current = FileDiff(path=new_p, old_path=old_p if old_p != new_p else None)
            files.append(current)
            cur_hunk = None
            in_hunk = False
            pending_old = None
            continue

        if line.startswith("new file mode "):
            if current:
                current.status = "added"
            continue
        if line.startswith("deleted file mode "):
            if current:
                current.status = "deleted"
            continue
        if line.startswith("rename from "):
            if current:
                current.status = "renamed"
                current.old_path = line[len("rename from ") :].strip()
            continue
        if line.startswith("rename to "):
            if current:
                current.status = "renamed"
                current.path = line[len("rename to ") :].strip()
            continue
        if line.startswith("Binary files ") or line == "GIT binary patch":
            if current:
                current.binary = True
            in_hunk = False
            continue

        if line.startswith("--- ") and not in_hunk:
            raw_old = _clean_diff_path(line[4:])
            if current is None:
                pending_old = raw_old
            elif raw_old == "/dev/null":
                current.status = "added"
            continue

        if line.startswith("+++ ") and not in_hunk:
            raw_new = _clean_diff_path(line[4:])
            if current is None:
                path = pending_old if raw_new == "/dev/null" and pending_old else raw_new
                status = "added" if pending_old == "/dev/null" else ("deleted" if raw_new == "/dev/null" else "modified")
                current = FileDiff(path=path, status=status)
                files.append(current)
                pending_old = None
            elif raw_new == "/dev/null":
                current.status = "deleted"
            continue

        m_hunk = _HUNK_RE.match(line)
        if m_hunk and current is not None:
            cur_hunk = HunkInfo(
                file_path=current.path,
                old_start=int(m_hunk.group(1)),
                new_start=int(m_hunk.group(3)),
                header=m_hunk.group(5).strip(),
            )
            current.hunks.append(cur_hunk)
            in_hunk = True
            continue

        if in_hunk and current is not None and cur_hunk is not None:
            if line.startswith("+") and not line.startswith("+++"):
                current.added += 1
                cur_hunk.added += 1
            elif line.startswith("-") and not line.startswith("---"):
                current.removed += 1
                cur_hunk.removed += 1
            elif line.startswith((" ", "\\")):
                continue
            else:
                in_hunk = False

    return DiffReport(files=files)


def group_by_extension(report: DiffReport) -> List[Dict[str, object]]:
    buckets: Dict[str, Dict[str, int]] = {}
    for f in report.files:
        ext = f.extension
        b = buckets.setdefault(ext, {"files": 0, "added": 0, "removed": 0, "churn": 0})
        b["files"] += 1
        b["added"] += f.added
        b["removed"] += f.removed
        b["churn"] += f.churn
    rows = [{"extension": ext, **vals} for ext, vals in buckets.items()]
    rows.sort(key=lambda r: (-int(r["churn"]), str(r["extension"])))
    return rows


def render_summary(
    report: DiffReport,
    *,
    sort_by: str = "order",
    width: int = 28,
) -> str:
    if not report.files:
        return "0 files changed"

    items = list(report.files)
    if sort_by == "churn":
        items.sort(key=lambda f: (-f.churn, f.path))
    elif sort_by == "added":
        items.sort(key=lambda f: (-f.added, f.path))
    elif sort_by == "removed":
        items.sort(key=lambda f: (-f.removed, f.path))
    elif sort_by == "name":
        items.sort(key=lambda f: f.path)

    max_churn = max((f.churn for f in items), default=1) or 1
    path_w = min(56, max(len(f.path) for f in items))
    lines: List[str] = []

    for f in items:
        label = f.path if len(f.path) <= path_w else "..." + f.path[-(path_w - 3) :]
        if f.binary:
            lines.append(f" {label.ljust(path_w)} | Bin ({f.status})")
            continue
        total_blocks = int(round((f.churn / max_churn) * width)) if f.churn else 0
        if f.churn > 0 and total_blocks == 0:
            total_blocks = 1
        add_blocks = int(round((f.added / f.churn) * total_blocks)) if f.churn else 0
        rem_blocks = max(0, total_blocks - add_blocks)
        if f.added > 0 and add_blocks == 0 and total_blocks > 0:
            add_blocks, rem_blocks = 1, max(0, total_blocks - 1)
        if f.removed > 0 and rem_blocks == 0 and total_blocks > 1:
            rem_blocks, add_blocks = 1, total_blocks - 1
        bar = "+" * add_blocks + "-" * rem_blocks
        lines.append(f" {label.ljust(path_w)} | {f.churn:5d} {bar}")

    lines.append(
        f" {len(report.files)} file(s) changed, {report.total_added} insertions(+), "
        f"{report.total_removed} deletions(-), {report.total_hunks} hunk(s)"
    )
    return "\n".join(lines)
