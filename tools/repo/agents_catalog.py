"""Verify every rule in root and nested AGENTS.md files is classified once (DOCS-01, P14)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .architecture_sync import TARGET_DIR
from .git_ops import list_index_files, read_staged_blobs_batch
from .ownership import load_module_registry

CATALOG_REL_PATH = "docs/agents-rules-catalog.yaml"
ENFORCEMENT_REL_PATH = f"{TARGET_DIR}/20-enforcement.md"
VALID_CLASSIFICATIONS: frozenset[str] = frozenset({"automated", "later_task", "judgment"})
IGNORED_TOP_DIRS: frozenset[str] = frozenset(
    {".git", ".venv", ".agents", ".claude", ".entire", "node_modules", "build", ".build", ".swiftpm"}
)
TABLE_ONLY_ROOT_SECTIONS: frozenset[str] = frozenset({"Commands"})
NESTED_METADATA_PREFIXES: tuple[str, ...] = (
    "- **Module / owned path:**",
    "- **Purpose:**",
    "- **Architecture:**",
)
GATE_ROW_RE = re.compile(r"^\|\s*([A-Z]+-\d+)\s*\|")
TOP_LIST_ITEM_RE = re.compile(r"^(?:-\s+|\d+\.\s+)(.+)$")
INDENTED_BULLET_RE = re.compile(r"^(\s+)-\s+(.+)$")
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
TITLE_RE = re.compile(r"^#\s+.+$")
TASK_FRONTMATTER_ID_RE = re.compile(r'^id:\s*["\']?([A-Za-z0-9-]+)["\']?\s*$')
MD_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")
WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class ExtractedRule:
    """Single normative rule extracted from a root or nested AGENTS.md file."""

    rel_path: str
    section: str
    text: str


def normalize_rule_text(raw: str) -> str:
    """Normalize whitespace and strip Markdown bold markers for deterministic rule matching."""
    without_bold = MD_BOLD_RE.sub(r"\1", raw)
    return WHITESPACE_RE.sub(" ", without_bold).strip()


def _flush_rule(rules: list[ExtractedRule], rel_path: str, section: str, parts: list[str]) -> None:
    if parts:
        normalized = normalize_rule_text(" ".join(parts))
        if normalized:
            rules.append(ExtractedRule(rel_path=rel_path, section=section, text=normalized))
        parts.clear()


def _extract_root_rules(rel_path: str, text: str) -> list[ExtractedRule]:
    """Extract every normative rule from root AGENTS.md, including preamble and nested sub-bullets."""
    rules: list[ExtractedRule] = []
    section = "Preamble"
    current_parts: list[str] = []
    in_list = False
    list_has_sub_bullets = False

    def _flush() -> None:
        nonlocal in_list, list_has_sub_bullets
        _flush_rule(rules, rel_path, section, current_parts)
        in_list = False
        list_has_sub_bullets = False

    for raw_line in text.splitlines():
        if TITLE_RE.match(raw_line) and section == "Preamble":
            continue
        sec_match = SECTION_RE.match(raw_line)
        if sec_match is not None:
            _flush()
            section = sec_match.group(1).strip()
            continue
        if section in TABLE_ONLY_ROOT_SECTIONS and raw_line.lstrip().startswith("|"):
            _flush()
            continue
        if not raw_line.strip():
            _flush()
            continue
        top_match = TOP_LIST_ITEM_RE.match(raw_line)
        if top_match is not None:
            _flush()
            in_list = True
            current_parts.append(top_match.group(1).strip())
            continue
        sub_match = INDENTED_BULLET_RE.match(raw_line)
        if sub_match is not None and in_list:
            # Drop container lead-in ending with ':' when splitting into individual sub-rules.
            lead = normalize_rule_text(" ".join(current_parts))
            if lead.endswith(":"):
                current_parts.clear()
            else:
                _flush_rule(rules, rel_path, section, current_parts)
            list_has_sub_bullets = True
            current_parts.append(sub_match.group(2).strip())
            continue
        if current_parts and (raw_line.startswith(" ") or not in_list):
            if list_has_sub_bullets and normalize_rule_text(" ".join(current_parts)).endswith(":"):
                current_parts.clear()
            current_parts.append(raw_line.strip())
            continue
        _flush()
        current_parts.append(raw_line.strip())
    _flush()
    return rules


def _extract_nested_rules(rel_path: str, text: str) -> list[ExtractedRule]:
    """Extract Layers & dependencies, Local red lines, and any unrecognized text (fail-closed)."""
    rules: list[ExtractedRule] = []
    in_red_lines = False
    pending_prose: list[str] = []

    def _flush_prose() -> None:
        _flush_rule(rules, rel_path, "Unstructured", pending_prose)

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            _flush_prose()
            continue
        if TITLE_RE.match(raw_line):
            _flush_prose()
            continue
        if any(stripped.startswith(prefix) for prefix in NESTED_METADATA_PREFIXES):
            _flush_prose()
            in_red_lines = False
            continue
        if stripped.startswith("- **Layers & dependencies:**"):
            _flush_prose()
            in_red_lines = False
            body = stripped.removeprefix("- **Layers & dependencies:**").strip()
            rules.append(
                ExtractedRule(rel_path=rel_path, section="Layers & dependencies", text=normalize_rule_text(body))
            )
            continue
        if stripped.startswith("- **Local red lines:**"):
            _flush_prose()
            in_red_lines = True
            continue
        sub_match = INDENTED_BULLET_RE.match(raw_line)
        if in_red_lines and sub_match is not None:
            _flush_prose()
            rules.append(
                ExtractedRule(
                    rel_path=rel_path,
                    section="Local red lines",
                    text=normalize_rule_text(sub_match.group(2)),
                )
            )
            continue
        in_red_lines = False
        top_match = TOP_LIST_ITEM_RE.match(raw_line)
        if top_match is not None:
            _flush_prose()
            rules.append(
                ExtractedRule(
                    rel_path=rel_path,
                    section="Unstructured",
                    text=normalize_rule_text(top_match.group(1)),
                )
            )
            continue
        pending_prose.append(stripped)
    _flush_prose()
    return rules


def extract_agents_rules(rel_path: str, text: str) -> list[ExtractedRule]:
    """Extract all normative rules from a root or nested AGENTS.md file."""
    if rel_path == "AGENTS.md":
        return _extract_root_rules(rel_path, text)
    return _extract_nested_rules(rel_path, text)


def _is_agents_file(rel_path: str) -> bool:
    posix = PurePosixPath(rel_path)
    if posix.name != "AGENTS.md":
        return False
    if rel_path.startswith(f"{TARGET_DIR}/"):
        return False
    return not any(part in IGNORED_TOP_DIRS for part in posix.parts)


def _load_gate_ids(enforcement_text: str) -> set[str]:
    gates: set[str] = set()
    for line in enforcement_text.splitlines():
        match = GATE_ROW_RE.match(line)
        if match is not None:
            gates.add(match.group(1))
    return gates


def _load_known_task_ids(root: Path, *, staged: bool) -> set[str]:
    task_ids: set[str] = set()
    prefixes = (f"{TARGET_DIR}/r1-delivery/tasks/", f"{TARGET_DIR}/r2-delivery/tasks/")
    if staged:
        index_files = sorted(
            p for p in list_index_files(root) if p.startswith(prefixes) and p.endswith(".md")
        )
        blobs = read_staged_blobs_batch(root, index_files)
        texts = [raw.decode("utf-8", errors="replace") for raw in blobs.values()]
    else:
        texts = []
        for rel_prefix in prefixes:
            task_dir = root / rel_prefix
            if task_dir.is_dir():
                for path in sorted(task_dir.glob("*.md")):
                    texts.append(path.read_text(encoding="utf-8", errors="replace"))
    for text in texts:
        for line in text.splitlines()[:15]:
            match = TASK_FRONTMATTER_ID_RE.match(line.strip())
            if match is not None:
                task_ids.add(match.group(1))
                break
    return task_ids


def _load_installed_skills(root: Path, *, staged: bool) -> set[str]:
    skills: set[str] = set()
    registry, reg_errors = load_module_registry(root, staged=staged)
    bases = ("", *(mod.path for mod in registry.modules)) if not reg_errors and registry is not None else ("",)
    allowed_prefixes = tuple(f"{base}/.agents/skills/" if base else ".agents/skills/" for base in bases)
    if staged:
        for rel in list_index_files(root):
            for prefix in allowed_prefixes:
                if not rel.startswith(prefix):
                    continue
                tail = PurePosixPath(rel[len(prefix) :]).parts
                if len(tail) == 2 and tail[1] == "SKILL.md":
                    skills.add(tail[0])
        return skills
    for base in bases:
        skills_dir = root / base / ".agents" / "skills" if base else root / ".agents" / "skills"
        if not skills_dir.is_dir():
            continue
        for entry in skills_dir.iterdir():
            if entry.is_dir() and (entry / "SKILL.md").is_file():
                skills.add(entry.name)
    return skills


def _load_repo_texts(
    root: Path,
    *,
    staged: bool,
) -> tuple[str | None, str | None, dict[str, str]]:
    if staged:
        index_files = sorted(list_index_files(root))
        agents_paths = [p for p in index_files if _is_agents_file(p)]
        blobs = read_staged_blobs_batch(root, [CATALOG_REL_PATH, ENFORCEMENT_REL_PATH, *agents_paths])
        cat_raw = blobs.get(CATALOG_REL_PATH)
        enf_raw = blobs.get(ENFORCEMENT_REL_PATH)
        agents = {p: blobs[p].decode("utf-8", errors="replace") for p in agents_paths if p in blobs}
        return (
            cat_raw.decode("utf-8", errors="replace") if cat_raw is not None else None,
            enf_raw.decode("utf-8", errors="replace") if enf_raw is not None else None,
            agents,
        )

    cat_path = root / CATALOG_REL_PATH
    enf_path = root / ENFORCEMENT_REL_PATH
    agents = {
        p.relative_to(root).as_posix(): p.read_text(encoding="utf-8", errors="replace")
        for p in sorted(root.rglob("AGENTS.md"))
        if p.is_file() and _is_agents_file(p.relative_to(root).as_posix())
    }
    return (
        cat_path.read_text(encoding="utf-8", errors="replace") if cat_path.is_file() else None,
        enf_path.read_text(encoding="utf-8", errors="replace") if enf_path.is_file() else None,
        agents,
    )


def _require_str(entry: dict[str, Any], key: str, label: str) -> tuple[str, list[str]]:
    val = entry.get(key)
    if not isinstance(val, str) or not val.strip():
        return "", [f"DOCS-CATALOG: {label}: missing required non-empty '{key}'"]
    return val.strip(), []


def _validate_automated(entry: dict[str, Any], label: str, known_gates: set[str]) -> list[str]:
    gate, g_err = _require_str(entry, "gate", label)
    _, cmd_err = _require_str(entry, "command", label)
    _, stg_err = _require_str(entry, "stage", label)
    errors = [*g_err, *cmd_err, *stg_err]
    if gate and gate not in known_gates:
        errors.append(f"DOCS-CATALOG: {label}: unknown gate '{gate}' (not in {ENFORCEMENT_REL_PATH})")
    errors.extend(
        f"DOCS-CATALOG: {label}: automated rule must not define '{key}'"
        for key in ("task", "skill")
        if key in entry
    )
    return errors


def _validate_later_task(
    entry: dict[str, Any],
    label: str,
    known_gates: set[str],
    known_tasks: set[str],
) -> list[str]:
    task, errors = _require_str(entry, "task", label)
    if task and task not in known_tasks:
        errors.append(f"DOCS-CATALOG: {label}: unknown task '{task}'")
    gate = entry.get("gate")
    if isinstance(gate, str) and gate.strip() and gate.strip() not in known_gates:
        errors.append(f"DOCS-CATALOG: {label}: unknown gate '{gate.strip()}'")
    errors.extend(
        f"DOCS-CATALOG: {label}: later_task rule must not define '{key}'"
        for key in ("command", "stage", "skill")
        if key in entry
    )
    return errors


def _validate_judgment(
    entry: dict[str, Any],
    label: str,
    known_tasks: set[str],
    installed_skills: set[str],
) -> list[str]:
    skill, errors = _require_str(entry, "skill", label)
    intro = entry.get("introduced_by")
    if isinstance(intro, str) and intro.strip():
        if intro.strip() not in known_tasks:
            errors.append(f"DOCS-CATALOG: {label}: unknown introduced_by task '{intro.strip()}'")
    elif skill and skill not in installed_skills:
        errors.append(
            f"DOCS-CATALOG: {label}: judgment skill '{skill}' not installed under .agents/skills/ "
            "(add introduced_by if delivered by a later task)"
        )
    errors.extend(
        f"DOCS-CATALOG: {label}: judgment rule must not define '{key}'"
        for key in ("command", "stage", "task")
        if key in entry
    )
    return errors


def _validate_classification(
    entry: dict[str, Any],
    label: str,
    *,
    known_gates: set[str],
    known_tasks: set[str],
    installed_skills: set[str],
) -> list[str]:
    cls, cls_errs = _require_str(entry, "classification", label)
    if cls_errs:
        return cls_errs
    if cls == "automated":
        return _validate_automated(entry, label, known_gates)
    if cls == "later_task":
        return _validate_later_task(entry, label, known_gates, known_tasks)
    if cls == "judgment":
        return _validate_judgment(entry, label, known_tasks, installed_skills)
    return [f"DOCS-CATALOG: {label}: invalid classification '{cls}'"]


def _validate_single_entry(
    item: Any,
    idx: int,
    *,
    expected_keys: dict[tuple[str, str], ExtractedRule],
    seen_ids: set[str],
    seen_keys: dict[tuple[str, str], str],
    known_gates: set[str],
    known_tasks: set[str],
    installed_skills: set[str],
) -> list[str]:
    if not isinstance(item, dict):
        return [f"DOCS-CATALOG: entry #{idx} must be a YAML mapping"]
    entry_id, errors = _require_str(item, "id", f"entry #{idx}")
    label = entry_id or f"entry #{idx}"
    if entry_id:
        if entry_id in seen_ids:
            errors.append(f"DOCS-CATALOG: duplicate entry id '{entry_id}'")
        seen_ids.add(entry_id)

    rel_file, f_errs = _require_str(item, "file", label)
    raw_rule, r_errs = _require_str(item, "rule", label)
    errors.extend([*f_errs, *r_errs])
    errors.extend(
        _validate_classification(
            item, label, known_gates=known_gates, known_tasks=known_tasks, installed_skills=installed_skills
        )
    )
    if not rel_file or not raw_rule:
        return errors
    key = (rel_file, normalize_rule_text(raw_rule))
    if key in seen_keys:
        errors.append(
            f"DOCS-CATALOG: {label}: duplicate classification for rule in '{rel_file}' "
            f"(already classified by '{seen_keys[key]}')"
        )
    else:
        seen_keys[key] = label
    if key not in expected_keys:
        errors.append(f"DOCS-CATALOG: {label}: catalog entry for '{rel_file}' matches no current AGENTS.md rule")
    return errors


def _validate_entries(
    raw_rules: list[Any],
    expected_keys: dict[tuple[str, str], ExtractedRule],
    *,
    known_gates: set[str],
    known_tasks: set[str],
    installed_skills: set[str],
) -> list[str]:
    errors: list[str] = []
    seen_ids: set[str] = set()
    seen_keys: dict[tuple[str, str], str] = {}
    for idx, item in enumerate(raw_rules, start=1):
        errors.extend(
            _validate_single_entry(
                item,
                idx,
                expected_keys=expected_keys,
                seen_ids=seen_ids,
                seen_keys=seen_keys,
                known_gates=known_gates,
                known_tasks=known_tasks,
                installed_skills=installed_skills,
            )
        )
    errors.extend(
        f"DOCS-CATALOG: {extracted.rel_path}: unclassified rule in '{extracted.section}': '{extracted.text[:100]}'"
        for key, extracted in sorted(expected_keys.items())
        if key not in seen_keys
    )
    return errors


def check_agents_catalog(
    root: Path,
    *,
    staged: bool = False,
) -> tuple[list[str], dict[str, int]]:
    """Verify docs/agents-rules-catalog.yaml covers every root and nested AGENTS.md rule once."""
    catalog_text, enforcement_text, agents_texts = _load_repo_texts(root, staged=staged)
    if catalog_text is None:
        return [f"DOCS-CATALOG: missing rule catalog '{CATALOG_REL_PATH}'"], {}
    if enforcement_text is None:
        return [f"DOCS-CATALOG: missing gate catalog '{ENFORCEMENT_REL_PATH}'"], {}
    if not agents_texts:
        return ["DOCS-CATALOG: no AGENTS.md files discovered"], {}

    try:
        loaded = yaml.safe_load(catalog_text)
    except yaml.YAMLError as exc:
        return [f"DOCS-CATALOG: {CATALOG_REL_PATH} failed to parse ({exc})"], {}
    if not isinstance(loaded, dict) or not isinstance(loaded.get("rules"), list):
        return [f"DOCS-CATALOG: {CATALOG_REL_PATH} must define a 'rules' list"], {}

    expected_keys: dict[tuple[str, str], ExtractedRule] = {}
    for rel_path, text in sorted(agents_texts.items()):
        for extracted in extract_agents_rules(rel_path, text):
            expected_keys[(extracted.rel_path, extracted.text)] = extracted

    errors = _validate_entries(
        loaded["rules"],
        expected_keys,
        known_gates=_load_gate_ids(enforcement_text),
        known_tasks=_load_known_task_ids(root, staged=staged),
        installed_skills=_load_installed_skills(root, staged=staged),
    )
    return errors, {
        "agents_files": len(agents_texts),
        "rules_extracted": len(expected_keys),
        "catalog_entries": len(loaded["rules"]),
    }
