"""Pure-stdlib Mozilla Public Suffix List parser and RegistrableDomain resolver (ADR-0045, FILTER-02)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .git_ops import read_staged_blobs_batch

BUNDLED_PSL_REL = Path("shared/contracts/sites/public_suffix_list.dat")
BUNDLED_PSL_REVISION = "a41d76414645d0089818616ea680f45238f35c83"
BUNDLED_PSL_SHA256 = "09b3c047888590d40e413a2e8a80beeb7a482c3c3b17be93d70210bcfec5a6c4"


def _encode_label_ascii(label: str) -> str | None:
    """Convert one Unicode or ASCII domain label to lowercase Punycode ASCII."""
    lowered = label.lower()
    if not lowered:
        return None
    if lowered.isascii():
        return lowered
    try:
        return lowered.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return None


def _normalize_labels(raw: str) -> tuple[str, ...] | None:
    if not raw or raw.startswith("."):
        return None
    parts = raw.lower().split(".")
    encoded: list[str] = []
    for part in parts:
        ascii_label = _encode_label_ascii(part)
        if ascii_label is None:
            return None
        encoded.append(ascii_label)
    return tuple(encoded)


@dataclass(frozen=True)
class PublicSuffixList:
    """Immutable compiled Public Suffix List (ICANN + PRIVATE sections, ADR-0045)."""

    exact_rules: frozenset[tuple[str, ...]]
    wildcard_rules: frozenset[tuple[str, ...]]
    exception_rules: frozenset[tuple[str, ...]]

    @classmethod
    def parse(cls, text: str) -> PublicSuffixList:
        """Parse an unmodified Mozilla public_suffix_list.dat payload."""
        exact: set[tuple[str, ...]] = set()
        wildcard: set[tuple[str, ...]] = set()
        exception: set[tuple[str, ...]] = set()

        for raw_line in text.splitlines():
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("//"):
                continue
            token = stripped.split()[0]
            if token.startswith("!"):
                labels = _normalize_labels(token[1:])
                if labels:
                    exception.add(labels)
            elif token.startswith("*."):
                labels = _normalize_labels(token[2:])
                if labels:
                    wildcard.add(labels)
            else:
                labels = _normalize_labels(token)
                if labels:
                    exact.add(labels)
        return cls(
            exact_rules=frozenset(exact),
            wildcard_rules=frozenset(wildcard),
            exception_rules=frozenset(exception),
        )

    def _public_suffix_length(self, labels: tuple[str, ...]) -> int:
        """Return the number of rightmost labels belonging to the prevailing public suffix."""
        best_len = 1  # Implicit '*' rule when no explicit rule matches.
        n = len(labels)
        for start in range(n):
            suffix = labels[start:]
            if suffix in self.exception_rules:
                return len(suffix) - 1
            if suffix in self.exact_rules:
                best_len = max(best_len, len(suffix))
            if len(suffix) >= 2 and suffix[1:] in self.wildcard_rules:
                best_len = max(best_len, len(suffix))
        return best_len

    def registrable_domain(self, host: str) -> str | None:
        """Return the registrable domain (public suffix + 1 label) for host, or None if invalid/suffix."""
        if not host or host.startswith("."):
            return None
        trimmed = host[:-1] if host.endswith(".") else host
        if not trimmed or trimmed.endswith("."):
            return None
        raw_labels = tuple(trimmed.lower().split("."))
        if any(not label for label in raw_labels):
            return None
        ascii_labels = _normalize_labels(trimmed)
        if ascii_labels is None:
            return None
        suffix_len = self._public_suffix_length(ascii_labels)
        if len(ascii_labels) <= suffix_len:
            return None
        reg_count = suffix_len + 1
        return ".".join(raw_labels[-reg_count:])


def load_bundled_psl(
    root: Path,
    *,
    staged: bool = False,
    psl_path: Path | None = None,
) -> tuple[PublicSuffixList | None, list[str]]:
    """Load the bundled Public Suffix List snapshot from disk or staged git index."""
    if psl_path is not None:
        if not psl_path.is_file():
            return None, [f"FILTER-02: missing Public Suffix List snapshot '{psl_path}'"]
        return PublicSuffixList.parse(psl_path.read_text(encoding="utf-8")), []

    rel_str = BUNDLED_PSL_REL.as_posix()
    if staged:
        raw = read_staged_blobs_batch(root, [rel_str]).get(rel_str)
        if raw is None:
            return None, [f"FILTER-02: missing staged Public Suffix List snapshot '{rel_str}'"]
        return PublicSuffixList.parse(raw.decode("utf-8")), []

    target = root / BUNDLED_PSL_REL
    if not target.is_file():
        return None, [f"FILTER-02: missing bundled Public Suffix List snapshot '{rel_str}'"]
    return PublicSuffixList.parse(target.read_text(encoding="utf-8")), []
