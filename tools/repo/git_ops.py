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


def _match_segments(path_parts: tuple[str, ...], pat_parts: tuple[str, ...]) -> bool:
    """Match normalized POSIX path segments where '*' never crosses '/' and '**' spans 0+ segments."""
    memo: dict[tuple[int, int], bool] = {}

    def _step(p_idx: int, pat_idx: int) -> bool:
        key = (p_idx, pat_idx)
        if key in memo:
            return memo[key]
        if pat_idx == len(pat_parts):
            result = p_idx == len(path_parts)
        elif pat_parts[pat_idx] == "**":
            result = _step(p_idx, pat_idx + 1) or (
                p_idx < len(path_parts) and _step(p_idx + 1, pat_idx)
            )
        elif p_idx < len(path_parts) and fnmatch.fnmatchcase(path_parts[p_idx], pat_parts[pat_idx]):
            result = _step(p_idx + 1, pat_idx + 1)
        else:
            result = False
        memo[key] = result
        return result

    return _step(0, 0)


def match_glob(path: str, pattern: str) -> bool:
    """Match a POSIX relative path against a glob supporting segment-scoped '*' and '**'."""
    norm_path = normalize_rel_path(path)
    norm_pattern = normalize_rel_path(pattern)
    path_parts = PurePosixPath(norm_path).parts
    pat_parts = PurePosixPath(norm_pattern).parts
    if not path_parts or not pat_parts:
        return False
    return _match_segments(path_parts, pat_parts)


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
    """Maintained changed-file operation shared by hooks, CI, and affected selection."""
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


def resolve_merge_base_strict(
    root: Path,
    *,
    base: str | None = None,
    head: str = "HEAD",
    default_base: str = "origin/main",
    gate_id: str = "AFFECTED-01",
) -> tuple[str | None, str | None]:
    """Resolve git merge-base between base (or origin/main) and head, failing closed if absent."""
    head_verify = run_git(root, ["rev-parse", "--verify", f"{head}^{{commit}}"], check=False)
    if head_verify.returncode != 0:
        return None, f"{gate_id}: cannot resolve head commit '{head}'"

    target_base = base.strip() if isinstance(base, str) and base.strip() else None
    if target_base is None:
        base_verify = run_git(root, ["rev-parse", "--verify", f"{default_base}^{{commit}}"], check=False)
        if base_verify.returncode != 0:
            return None, (
                f"{gate_id}: missing merge base — '{default_base}' does not exist; "
                "fetch origin or pass --base <ref>"
            )
        target_base = default_base
    else:
        base_verify = run_git(root, ["rev-parse", "--verify", f"{target_base}^{{commit}}"], check=False)
        if base_verify.returncode != 0:
            return None, f"{gate_id}: missing merge base — base ref '{target_base}' does not exist"

    proc = run_git(root, ["merge-base", target_base, head], check=False)
    merge_base = proc.stdout.decode("utf-8", errors="replace").strip()
    if proc.returncode != 0 or not merge_base:
        stderr = proc.stderr.decode("utf-8", errors="replace").strip()
        detail = f" ({stderr})" if stderr else ""
        return None, (
            f"{gate_id}: missing merge base between '{target_base}' and '{head}'{detail}"
        )
    return merge_base, None


def _run_nul_git_paths(
    root: Path,
    args: list[str],
    *,
    label: str,
    gate_id: str,
) -> tuple[list[str], str | None]:
    proc = run_git(root, args, check=False)
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", errors="replace").strip()
        return [], f"{gate_id}: git {label} failed ({stderr or f'exit {proc.returncode}'})"
    return _decode_nul_paths(proc.stdout), None


def list_changed_files_strict(
    root: Path,
    *,
    staged: bool = False,
    base: str | None = None,
    head: str = "HEAD",
    include_deleted: bool = True,
    include_worktree: bool = True,
    gate_id: str = "AFFECTED-01",
) -> tuple[list[str], str | None, str | None]:
    """Collect changed paths fail-closed with strict merge-base, NUL framing, and no rename collapsing."""
    diff_filter = "ACMRTD" if include_deleted else "ACMRT"
    if staged:
        paths, err = _run_nul_git_paths(
            root,
            ["diff", "--cached", "--no-renames", "--name-only", f"--diff-filter={diff_filter}", "-z"],
            label="diff --cached",
            gate_id=gate_id,
        )
        return paths, None, err

    merge_base, mb_err = resolve_merge_base_strict(root, base=base, head=head, gate_id=gate_id)
    if mb_err is not None or merge_base is None:
        return [], None, mb_err or f"{gate_id}: missing merge base"

    committed, diff_err = _run_nul_git_paths(
        root,
        ["diff", "--no-renames", "--name-only", f"--diff-filter={diff_filter}", "-z", merge_base, head],
        label=f"diff {merge_base[:12]}..{head}",
        gate_id=gate_id,
    )
    if diff_err is not None:
        return [], merge_base, diff_err

    all_paths: set[str] = set(committed)
    if include_worktree and base is None and head == "HEAD":
        worktree_cmds = (
            (["diff", "--cached", "--no-renames", "--name-only", f"--diff-filter={diff_filter}", "-z"], "diff --cached"),
            (["diff", "--no-renames", "--name-only", f"--diff-filter={diff_filter}", "-z"], "diff worktree"),
            (["ls-files", "--others", "--exclude-standard", "-z"], "ls-files --others"),
        )
        for cmd, label in worktree_cmds:
            extra, extra_err = _run_nul_git_paths(root, cmd, label=label, gate_id=gate_id)
            if extra_err is not None:
                return [], merge_base, extra_err
            all_paths.update(extra)

    return sorted(all_paths), merge_base, None


def list_index_files(root: Path) -> set[str]:
    """List every path currently present in the git index in a single command."""
    proc = run_git(root, ["ls-files", "-z"], check=False)
    if proc.returncode != 0:
        return set()
    return set(_decode_nul_paths(proc.stdout))


def list_repo_files(root: Path, *, staged: bool = False) -> list[str]:
    """Return sorted tracked (and, when not staged, untracked non-ignored) repo-relative paths."""
    files = list_index_files(root)
    if not staged:
        untracked = run_git(root, ["ls-files", "--others", "--exclude-standard", "-z"], check=False)
        if untracked.returncode == 0:
            files.update(_decode_nul_paths(untracked.stdout))
    return sorted(files)


def list_index_modes(root: Path) -> dict[str, str]:
    """Return a map of staged index path -> octal git mode (e.g. '100644', '120000')."""
    proc = run_git(root, ["ls-files", "-s", "-z"], check=False)
    if proc.returncode != 0:
        return {}
    modes: dict[str, str] = {}
    for entry in proc.stdout.split(b"\x00"):
        if not entry or b"\t" not in entry:
            continue
        meta, raw_path = entry.split(b"\t", 1)
        parts = meta.decode("utf-8", errors="replace").split()
        if parts:
            modes[raw_path.decode("utf-8")] = parts[0]
    return modes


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
