"""Git file discovery, diff-scoped file listing, and recursive glob matching."""

from __future__ import annotations

import fnmatch
import subprocess
from pathlib import Path, PurePosixPath


def run_git(
    root: Path,
    args: list[str],
    *,
    check: bool = True,
) -> subprocess.CompletedProcess[bytes]:
    """Run git in root and capture raw stdout/stderr."""
    return subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        check=check,
    )


def normalize_rel_path(value: str) -> str:
    """Normalize a relative POSIX path while preserving dotfile prefixes."""
    norm = value
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/")


def match_glob(path: str, pattern: str) -> bool:
    """Match a POSIX relative path against a glob supporting recursive '**'."""
    norm_path = normalize_rel_path(path)
    norm_pattern = normalize_rel_path(pattern)
    if "**" not in norm_pattern:
        return fnmatch.fnmatchcase(norm_path, norm_pattern)
    if norm_pattern.startswith("**/"):
        tail = norm_pattern[3:]
        parts = PurePosixPath(norm_path).parts
        return any(
            match_glob("/".join(parts[idx:]), tail)
            for idx in range(len(parts))
        )
    if norm_pattern.endswith("/**") and norm_pattern.count("**") == 1:
        prefix = norm_pattern[:-3].rstrip("/")
        if "*" not in prefix and "?" not in prefix:
            return norm_path == prefix or norm_path.startswith(prefix + "/")
        parts = PurePosixPath(norm_path).parts
        return any(
            fnmatch.fnmatchcase("/".join(parts[:idx]), prefix)
            for idx in range(1, len(parts) + 1)
        )
    return PurePosixPath(norm_path).match(norm_pattern)


def _decode_nul_paths(raw: bytes) -> list[str]:
    return sorted({item.decode("utf-8") for item in raw.split(b"\x00") if item})


def list_staged_paths(root: Path, *, include_deleted: bool = False) -> list[str]:
    """List paths staged in the git index without collapsing renames."""
    diff_filter = "ACMRTD" if include_deleted else "ACMRT"
    proc = run_git(
        root,
        ["diff", "--cached", "--no-renames", "--name-only", f"--diff-filter={diff_filter}", "-z"],
    )
    return _decode_nul_paths(proc.stdout)


def list_diff_paths(
    root: Path,
    *,
    base: str,
    head: str = "HEAD",
    include_deleted: bool = False,
) -> list[str]:
    """List paths changed between base and head without collapsing renames."""
    diff_filter = "ACMRTD" if include_deleted else "ACMRT"
    proc = run_git(
        root,
        [
            "diff",
            "--no-renames",
            "--name-only",
            f"--diff-filter={diff_filter}",
            "-z",
            f"{base}...{head}",
        ],
        check=False,
    )
    if proc.returncode != 0:
        proc = run_git(
            root,
            [
                "diff",
                "--no-renames",
                "--name-only",
                f"--diff-filter={diff_filter}",
                "-z",
                base,
                head,
            ],
        )
    return _decode_nul_paths(proc.stdout)


def list_changed_files(
    root: Path,
    *,
    staged: bool = False,
    base: str | None = None,
    head: str = "HEAD",
    include_deleted: bool = False,
) -> list[str]:
    """Maintained changed-file operation shared by hooks, CI, and future affected selection."""
    if staged:
        return list_staged_paths(root, include_deleted=include_deleted)
    if base:
        return list_diff_paths(
            root,
            base=base,
            head=head,
            include_deleted=include_deleted,
        )
    paths: set[str] = set()
    if run_git(root, ["rev-parse", "--verify", "origin/main"], check=False).returncode == 0:
        paths.update(
            list_diff_paths(
                root,
                base="origin/main",
                head=head,
                include_deleted=include_deleted,
            )
        )
    paths.update(list_staged_paths(root, include_deleted=include_deleted))
    diff_filter = "ACMRTD" if include_deleted else "ACMRT"
    unstaged = run_git(
        root,
        ["diff", "--no-renames", "--name-only", f"--diff-filter={diff_filter}", "-z"],
        check=False,
    )
    if unstaged.returncode == 0:
        paths.update(_decode_nul_paths(unstaged.stdout))
    untracked = run_git(
        root,
        ["ls-files", "--others", "--exclude-standard", "-z"],
        check=False,
    )
    if untracked.returncode == 0:
        paths.update(_decode_nul_paths(untracked.stdout))
    return sorted(paths)


def list_index_files(root: Path) -> set[str]:
    """List every path currently present in the git index in a single command."""
    proc = run_git(root, ["ls-files", "-z"], check=False)
    if proc.returncode != 0:
        return set()
    return set(_decode_nul_paths(proc.stdout))


def read_staged_blobs_batch(root: Path, rel_paths: list[str]) -> dict[str, bytes]:
    """Read multiple index blobs in one `git cat-file --batch` invocation."""
    if not rel_paths:
        return {}
    stdin_payload = "".join(f":{rel}\n" for rel in rel_paths).encode("utf-8")
    proc = subprocess.run(
        ["git", "cat-file", "--batch"],
        cwd=root,
        input=stdin_payload,
        capture_output=True,
        check=True,
    )
    out = proc.stdout
    pos = 0
    result: dict[str, bytes] = {}
    for rel in rel_paths:
        nl = out.index(b"\n", pos)
        header = out[pos:nl].decode("utf-8", errors="replace")
        pos = nl + 1
        if header.endswith(" missing"):
            continue
        size = int(header.rsplit(" ", 1)[1])
        result[rel] = out[pos : pos + size]
        pos += size + 1
    return result
