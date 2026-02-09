#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════╗
║        AgentMigrator - Claude Code → OpenCode Migrator v2.1     ║
║                                                                  ║
║  Phase 1: Migrate custom Agents                                  ║
║  Phase 2: Migrate Skills (directories + scripts + resources)     ║
║                                                                  ║
║  Author: Obsidiaan Tech Consultancy                              ║
╚══════════════════════════════════════════════════════════════════╝

Usage:
    python migrate_agents.py                           # Interactive mode
    python migrate_agents.py --scan                    # Scan agents
    python migrate_agents.py --scan-skills             # Scan skills
    python migrate_agents.py --scan-all                # Scan everything
    python migrate_agents.py --migrate                 # Migrate agents
    python migrate_agents.py --migrate-skills          # Migrate skills
    python migrate_agents.py --migrate-all             # Migrate everything
    python migrate_agents.py --migrate <name>          # Migrate specific agent
    python migrate_agents.py --migrate-skills <name>   # Migrate specific skill
    python migrate_agents.py --sync                    # Sync status
    python migrate_agents.py --diff <name>             # Agent diff
    python migrate_agents.py --diff-skill <name>       # Skill diff
    python migrate_agents.py --dry-run --migrate-all   # Simulate everything
    python migrate_agents.py --lang es                 # Spanish UI
"""

import os
import sys
import re
import shutil
import argparse
import hashlib
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional, List

# ──────────────────────────────────────────────────────────────
# Internationalization (i18n)
# ──────────────────────────────────────────────────────────────

STRINGS = {
    "en": {
        "banner_title": "AgentMigrator — Claude Code → OpenCode  v2.1",
        "banner_sub": "Phase 1: Agents  ·  Phase 2: Skills",
        "menu_title": "What would you like to do?",
        "menu_p1": "── Phase 1: Agents ──",
        "menu_p2": "── Phase 2: Skills ──",
        "menu_general": "── General ──",
        "menu_1": "Scan agents",
        "menu_2": "Migrate all agents",
        "menu_3": "Migrate a specific agent",
        "menu_4": "View agent diff",
        "menu_5": "Scan skills",
        "menu_6": "Migrate all skills",
        "menu_7": "Migrate a specific skill",
        "menu_8": "View skill diff",
        "menu_9": "Scan everything",
        "menu_a": "Migrate everything (Phase 1 + 2)",
        "menu_s": "Sync status",
        "menu_d": "Full dry-run",
        "menu_0": "Exit",
        "goodbye": "Goodbye!",
        "no_agents_found": "No Claude Code agents found.",
        "no_skills_found": "No Claude Code skills found.",
        "agents_header": "Claude Code Agents",
        "skills_header": "Claude Code Skills",
        "summary": "Summary",
        "phase1_agents": "Phase 1 — Agents:",
        "phase2_skills": "Phase 2 — Skills:",
        "migrated": "Migrated",
        "skipped": "Skipped",
        "errors": "Errors",
        "nothing_to_migrate": "Nothing to migrate.",
        "migrating_agents": "Phase 1 — Migrating {n} agent(s)...",
        "migrating_skills": "Phase 2 — Migrating {n} skill(s)...",
        "agent_not_found": "Agent '{name}' not found.",
        "skill_not_found": "Skill '{name}' not found.",
        "available": "Available",
        "already_exists": "Already exists: {name}",
        "overwrite_prompt": "Overwrite '{name}'? [y]es / [n]o / [a]ll / [s]kip all: ",
        "overwrite_all_confirm": "Overwrite ALL existing items without asking? (y/N): ",
        "enter_name": "Name: ",
        "sync_header": "Synchronization Status",
        "sync_agents": "── Agents ──",
        "sync_skills": "── Skills ──",
        "sync_ok": "Sync",
        "sync_desync": "Desync",
        "sync_only_cc": "Only in Claude Code",
        "sync_only_oc": "Only in OpenCode",
        "sync_path_missing": "Path not found",
        "no_cc_agents": "No Claude Code agents.",
        "no_cc_skills": "No Claude Code skills.",
        "dry_run_tag": "[DRY-RUN] ",
        "dry_run_write": "[DRY-RUN] Would write: {path}",
        "migrated_agent": "{name} → {path}",
        "migrated_skill": "{name} → {path}/ ({n} files)",
        "error_migrating": "Error: {name} — {err}",
        "files_col": "Files",
        "size_col": "Size",
        "diff_original": "── Original (Claude Code) ──",
        "diff_migrated": "── Migrated (OpenCode) ──",
        "diff_extras": "── Extra files (copied as-is) ──",
        "more_lines": "... ({n} more lines)",
        "col_num": "#",
        "col_name": "Name",
        "col_scope": "Scope",
        "col_model": "Model",
        "col_tools": "Tools",
        "col_desc": "Desc",
        "total": "Total: {n}",
    },
    "es": {
        "banner_title": "AgentMigrator — Claude Code → OpenCode  v2.1",
        "banner_sub": "Fase 1: Agentes  ·  Fase 2: Skills",
        "menu_title": "¿Qué quieres hacer?",
        "menu_p1": "── Fase 1: Agentes ──",
        "menu_p2": "── Fase 2: Skills ──",
        "menu_general": "── General ──",
        "menu_1": "Escanear agentes",
        "menu_2": "Migrar todos los agentes",
        "menu_3": "Migrar un agente específico",
        "menu_4": "Ver diff de un agente",
        "menu_5": "Escanear skills",
        "menu_6": "Migrar todos los skills",
        "menu_7": "Migrar un skill específico",
        "menu_8": "Ver diff de un skill",
        "menu_9": "Escanear todo",
        "menu_a": "Migrar todo (Fase 1 + 2)",
        "menu_s": "Estado de sincronización",
        "menu_d": "Dry-run completo",
        "menu_0": "Salir",
        "goodbye": "¡Hasta luego!",
        "no_agents_found": "No se encontraron agentes de Claude Code.",
        "no_skills_found": "No se encontraron skills de Claude Code.",
        "agents_header": "Agentes de Claude Code",
        "skills_header": "Skills de Claude Code",
        "summary": "Resumen",
        "phase1_agents": "Fase 1 — Agentes:",
        "phase2_skills": "Fase 2 — Skills:",
        "migrated": "Migrados",
        "skipped": "Saltados",
        "errors": "Errores",
        "nothing_to_migrate": "Nada que migrar.",
        "migrating_agents": "Fase 1 — Migrando {n} agente(s)...",
        "migrating_skills": "Fase 2 — Migrando {n} skill(s)...",
        "agent_not_found": "Agente '{name}' no encontrado.",
        "skill_not_found": "Skill '{name}' no encontrado.",
        "available": "Disponibles",
        "already_exists": "Ya existe: {name}",
        "overwrite_prompt": "¿Sobrescribir '{name}'? [y]sí / [n]o / [a]todos / [s]altar todos: ",
        "overwrite_all_confirm": "¿Sobrescribir TODOS los existentes sin preguntar? (s/N): ",
        "enter_name": "Nombre: ",
        "sync_header": "Estado de sincronización",
        "sync_agents": "── Agentes ──",
        "sync_skills": "── Skills ──",
        "sync_ok": "Sync",
        "sync_desync": "Desync",
        "sync_only_cc": "Solo en Claude Code",
        "sync_only_oc": "Solo en OpenCode",
        "sync_path_missing": "Ruta no encontrada",
        "no_cc_agents": "No hay agentes de Claude Code.",
        "no_cc_skills": "No hay skills de Claude Code.",
        "dry_run_tag": "[DRY-RUN] ",
        "dry_run_write": "[DRY-RUN] Escribiría: {path}",
        "migrated_agent": "{name} → {path}",
        "migrated_skill": "{name} → {path}/ ({n} archivos)",
        "error_migrating": "Error: {name} — {err}",
        "files_col": "Archivos",
        "size_col": "Tamaño",
        "diff_original": "── Original (Claude Code) ──",
        "diff_migrated": "── Migrado (OpenCode) ──",
        "diff_extras": "── Archivos extra (copiados tal cual) ──",
        "more_lines": "... ({n} líneas más)",
        "col_num": "#",
        "col_name": "Nombre",
        "col_scope": "Scope",
        "col_model": "Modelo",
        "col_tools": "Tools",
        "col_desc": "Desc",
        "total": "Total: {n}",
    },
}

# Active language (set via --lang flag)
_LANG = "en"


def t(key: str, **kwargs) -> str:
    """Get translated string for the active language."""
    text = STRINGS.get(_LANG, STRINGS["en"]).get(key, key)
    if kwargs:
        text = text.format(**kwargs)
    return text


# ──────────────────────────────────────────────────────────────
# Path configuration
# ──────────────────────────────────────────────────────────────

HOME = Path.home()

CLAUDE_AGENTS_PATHS = {
    "global": HOME / ".claude" / "agents",
    "project": Path(".claude") / "agents",
}
OPENCODE_AGENTS_PATHS = {
    "global": HOME / ".config" / "opencode" / "agent",
    "project": Path(".opencode") / "agent",
}
CLAUDE_SKILLS_PATHS = {
    "global": HOME / ".claude" / "skills",
    "project": Path(".claude") / "skills",
}
OPENCODE_SKILLS_PATHS = {
    "global": HOME / ".config" / "opencode" / "skills",
    "project": Path(".opencode") / "skills",
}
AGENTS_STANDARD_SKILLS_PATHS = {
    "global": HOME / ".agents" / "skills",
    "project": Path(".agents") / "skills",
}

BACKUP_DIR = HOME / ".agent-migration-backups"
MIGRATION_LOG = HOME / ".agent-migration.log"

# ──────────────────────────────────────────────────────────────
# Terminal colors
# ──────────────────────────────────────────────────────────────

class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"

    @staticmethod
    def disable():
        for attr in ["RESET", "BOLD", "DIM", "RED", "GREEN", "YELLOW",
                      "BLUE", "MAGENTA", "CYAN", "WHITE"]:
            setattr(C, attr, "")


# ──────────────────────────────────────────────────────────────
# Tool and model mappings (Claude Code → OpenCode)
# ──────────────────────────────────────────────────────────────

TOOL_MAPPING = {
    "Read": {"read": True},
    "Write": {"write": True},
    "Edit": {"edit": True},
    "Bash": {"bash": True},
    "Glob": {"glob": True},
    "Grep": {"grep": True},
    "WebFetch": {"web_fetch": True},
    "WebSearch": {"web_search": True},
    "TodoRead": {"read_plan": True},
    "TodoWrite": {"update_plan": True},
    "Task": {"task": True},
    "Skill": {"use_skill": True},
    "MultiTool": {"multi_tool": True},
}

MODEL_MAPPING = {
    "opus": "anthropic/claude-opus-4-6",
    "sonnet": "anthropic/claude-sonnet-4-5-20250929",
    "haiku": "anthropic/claude-haiku-4-5-20251001",
    "inherit": None,
    "claude-3-5-sonnet": "anthropic/claude-sonnet-4-5-20250929",
    "claude-3-5-haiku": "anthropic/claude-haiku-4-5-20251001",
    "claude-3-opus": "anthropic/claude-opus-4-6",
}

TEMPERATURE_HINTS = {
    "review": 0.2, "audit": 0.2, "security": 0.1,
    "test": 0.2, "creative": 0.7, "write": 0.6,
    "document": 0.5, "plan": 0.4, "architect": 0.3,
    "debug": 0.2, "explore": 0.1, "default": 0.3,
}

# Tool references translated inside prompts
PROMPT_TOOL_TRANSLATIONS = {
    "TodoWrite": "update_plan",
    "TodoRead": "read_plan",
    "Task tool": "subagent system (@mention)",
    "Skill tool": "use_skill tool",
}


# ──────────────────────────────────────────────────────────────
# Data models
# ──────────────────────────────────────────────────────────────

@dataclass
class ClaudeAgent:
    filepath: Path
    name: str = ""
    description: str = ""
    tools: list = field(default_factory=list)
    model: str = "inherit"
    system_prompt: str = ""
    raw_frontmatter: dict = field(default_factory=dict)
    scope: str = "global"

    @property
    def is_read_only(self) -> bool:
        return not any(t in {"Write", "Edit", "Bash", "Task"} for t in self.tools)

    @property
    def agent_type_hint(self) -> str:
        combined = (self.name + " " + self.description).lower()
        for hint in TEMPERATURE_HINTS:
            if hint in combined:
                return hint
        return "default"


@dataclass
class ClaudeSkill:
    directory: Path
    skill_md_path: Path
    name: str = ""
    description: str = ""
    system_prompt: str = ""
    raw_frontmatter: dict = field(default_factory=dict)
    scope: str = "global"
    extra_files: list = field(default_factory=list)

    @property
    def total_files(self) -> int:
        return 1 + len(self.extra_files)

    @property
    def total_size_kb(self) -> float:
        total = self.skill_md_path.stat().st_size if self.skill_md_path.exists() else 0
        for f in self.extra_files:
            if f.exists():
                total += f.stat().st_size
        return round(total / 1024, 1)


@dataclass
class OpenCodeAgent:
    filepath: Path
    description: str = ""
    mode: str = "subagent"
    model: Optional[str] = None
    temperature: float = 0.3
    system_prompt: str = ""
    raw_frontmatter: dict = field(default_factory=dict)
    scope: str = "global"


# ──────────────────────────────────────────────────────────────
# Simple YAML frontmatter parser
# ──────────────────────────────────────────────────────────────

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)", re.DOTALL)


def parse_yaml_simple(text: str) -> dict:
    """Parse simple YAML frontmatter into a dict (no external dependencies)."""
    result = {}
    current_key = None
    current_dict = None
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" in stripped and not stripped.endswith(":"):
            key, _, value = stripped.partition(":")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if current_dict is not None and (line.startswith("  ") or line.startswith("\t")):
                if value.lower() in ("true", "false"):
                    value = value.lower() == "true"
                result[current_key][key] = value
            else:
                current_dict = None
                current_key = None
                if value.lower() in ("true", "false"):
                    value = value.lower() == "true"
                result[key] = value
        elif stripped.endswith(":"):
            current_key = stripped[:-1].strip()
            current_dict = {}
            result[current_key] = current_dict
    return result


def parse_frontmatter(content: str):
    """Split markdown content into frontmatter dict and body text."""
    match = FRONTMATTER_RE.match(content)
    if not match:
        return {}, content.strip()
    return parse_yaml_simple(match.group(1)), match.group(2).strip()


# ──────────────────────────────────────────────────────────────
# Scanner — finds agents and skills across the filesystem
# ──────────────────────────────────────────────────────────────

class Scanner:

    @staticmethod
    def scan_claude_agents() -> List[ClaudeAgent]:
        """Scan all Claude Code agent .md files (global + project)."""
        agents = []
        for scope, path in CLAUDE_AGENTS_PATHS.items():
            if not path.exists():
                continue
            for f in sorted(path.iterdir()):
                if f.suffix == ".md" and f.is_file():
                    try:
                        content = f.read_text(encoding="utf-8")
                    except Exception:
                        continue
                    fm, body = parse_frontmatter(content)
                    tools_raw = fm.get("tools", "")
                    tools = ([t.strip() for t in tools_raw.split(",") if t.strip()]
                             if isinstance(tools_raw, str) else list(tools_raw or []))
                    agents.append(ClaudeAgent(
                        filepath=f, name=fm.get("name", f.stem),
                        description=fm.get("description", ""), tools=tools,
                        model=fm.get("model", "inherit"), system_prompt=body,
                        raw_frontmatter=fm, scope=scope,
                    ))
        return agents

    @staticmethod
    def scan_opencode_agents() -> List[OpenCodeAgent]:
        """Scan all OpenCode agent .md files (global + project)."""
        agents = []
        for scope, path in OPENCODE_AGENTS_PATHS.items():
            if not path.exists():
                continue
            for f in sorted(path.iterdir()):
                if f.suffix == ".md" and f.is_file():
                    try:
                        content = f.read_text(encoding="utf-8")
                    except Exception:
                        continue
                    fm, body = parse_frontmatter(content)
                    agents.append(OpenCodeAgent(
                        filepath=f, description=fm.get("description", ""),
                        mode=fm.get("mode", "subagent"), model=fm.get("model"),
                        temperature=float(fm.get("temperature", 0.3)),
                        system_prompt=body, raw_frontmatter=fm, scope=scope,
                    ))
        return agents

    @staticmethod
    def _collect_extra_files(skill_dir: Path) -> List[Path]:
        """Collect all files in a skill directory except SKILL.md."""
        return [item for item in sorted(skill_dir.rglob("*"))
                if item.is_file() and item.name != "SKILL.md"]

    @classmethod
    def scan_claude_skills(cls) -> List[ClaudeSkill]:
        """Scan all Claude Code skill directories (global + project)."""
        skills = []
        for scope, base in CLAUDE_SKILLS_PATHS.items():
            if not base.exists():
                continue
            for d in sorted(base.iterdir()):
                if not d.is_dir():
                    continue
                md = d / "SKILL.md"
                if not md.exists():
                    continue
                try:
                    content = md.read_text(encoding="utf-8")
                except Exception:
                    continue
                fm, body = parse_frontmatter(content)
                skills.append(ClaudeSkill(
                    directory=d, skill_md_path=md,
                    name=fm.get("name", d.name),
                    description=fm.get("description", ""),
                    system_prompt=body, raw_frontmatter=fm,
                    scope=scope, extra_files=cls._collect_extra_files(d),
                ))
        return skills

    @classmethod
    def scan_opencode_skills(cls) -> List[ClaudeSkill]:
        """Scan all OpenCode skill directories (native + agent standard paths)."""
        skills = []
        all_paths = [
            ("global", OPENCODE_SKILLS_PATHS["global"]),
            ("project", OPENCODE_SKILLS_PATHS["project"]),
            ("global", AGENTS_STANDARD_SKILLS_PATHS["global"]),
            ("project", AGENTS_STANDARD_SKILLS_PATHS["project"]),
        ]
        seen = set()
        for scope, base in all_paths:
            if not base.exists():
                continue
            for d in sorted(base.iterdir()):
                if not d.is_dir() or d.name in seen:
                    continue
                md = d / "SKILL.md"
                if not md.exists():
                    continue
                seen.add(d.name)
                try:
                    content = md.read_text(encoding="utf-8")
                except Exception:
                    continue
                fm, body = parse_frontmatter(content)
                skills.append(ClaudeSkill(
                    directory=d, skill_md_path=md,
                    name=fm.get("name", d.name),
                    description=fm.get("description", ""),
                    system_prompt=body, raw_frontmatter=fm,
                    scope=scope, extra_files=cls._collect_extra_files(d),
                ))
        return skills


# ──────────────────────────────────────────────────────────────
# Phase 1 Engine — Agent conversion
# ──────────────────────────────────────────────────────────────

class AgentEngine:

    @staticmethod
    def translate_tools(tools: list) -> dict:
        """Convert Claude Code tool list to OpenCode boolean flags."""
        oc = {}
        for tool in tools:
            tool = tool.strip()
            if tool in TOOL_MAPPING:
                oc.update(TOOL_MAPPING[tool])
            else:
                oc[tool.lower()] = True
        return oc

    @staticmethod
    def translate_model(model: str) -> Optional[str]:
        """Convert Claude Code model shorthand to OpenCode full path."""
        m = model.lower().strip()
        if m in MODEL_MAPPING:
            return MODEL_MAPPING[m]
        return model if "/" in model else None

    @staticmethod
    def generate_permissions(tools: list) -> dict:
        """Generate granular OpenCode permissions from Claude Code tool list."""
        perms = {}
        if "Bash" in tools:
            perms["bash"] = {
                '"git *"': "allow", '"npm *"': "allow", '"npx *"': "allow",
                '"python *"': "allow", '"pip *"': "allow", '"cargo *"': "allow",
                '"ls *"': "allow", '"cat *"': "allow", '"find *"': "allow",
                '"grep *"': "allow", '"*"': "ask",
            }
        if "Write" in tools or "Edit" in tools:
            perms["edit"] = "allow"
            perms["write"] = "allow"
        return perms

    @classmethod
    def convert(cls, agent: ClaudeAgent) -> str:
        """Convert a Claude Code agent to OpenCode .md format."""
        oc_tools = cls.translate_tools(agent.tools)
        oc_model = cls.translate_model(agent.model)
        temp = TEMPERATURE_HINTS.get(agent.agent_type_hint, 0.3)
        perms = cls.generate_permissions(agent.tools)

        lines = ["---"]
        lines.append(f"description: {agent.description}")
        lines.append("mode: subagent")
        if oc_model:
            lines.append(f"model: {oc_model}")
        lines.append(f"temperature: {temp}")

        if oc_tools:
            lines.append("tools:")
            for k, v in oc_tools.items():
                lines.append(f"  {k}: {str(v).lower()}")

        if perms:
            lines.append("permissions:")
            for pk, pv in perms.items():
                if isinstance(pv, dict):
                    lines.append(f"  {pk}:")
                    for rule, action in pv.items():
                        lines.append(f"    {rule}: {action}")
                else:
                    lines.append(f"  {pk}: {pv}")

        lines.append("---")
        lines.append("")

        # Translate tool references in the system prompt
        prompt = agent.system_prompt
        for old, new in PROMPT_TOOL_TRANSLATIONS.items():
            prompt = prompt.replace(old, new)
        lines.append(prompt)
        return "\n".join(lines)


# ──────────────────────────────────────────────────────────────
# Phase 2 Engine — Skill conversion
# ──────────────────────────────────────────────────────────────

class SkillEngine:

    @staticmethod
    def translate_body(content: str) -> str:
        """Translate tool references inside a skill's markdown body."""
        result = content
        for old, new in PROMPT_TOOL_TRANSLATIONS.items():
            result = result.replace(old, new)
        return result

    @classmethod
    def convert(cls, skill: ClaudeSkill) -> str:
        """Convert a Claude Code SKILL.md to OpenCode-compatible format."""
        translated_body = cls.translate_body(skill.system_prompt)
        fm = skill.raw_frontmatter

        lines = ["---"]
        lines.append(f"name: {fm.get('name', skill.directory.name)}")
        lines.append(f"description: {fm.get('description', '')}")

        # Preserve optional standard fields
        for key in ["license", "version"]:
            if key in fm:
                lines.append(f"{key}: {fm[key]}")

        # Add compatibility marker
        if "compatibility" not in fm:
            lines.append("compatibility: claude-code, opencode")
        else:
            lines.append(f"compatibility: {fm['compatibility']}")

        # Preserve metadata block
        if "metadata" in fm and isinstance(fm["metadata"], dict):
            lines.append("metadata:")
            for mk, mv in fm["metadata"].items():
                lines.append(f"  {mk}: {mv}")

        # Preserve Claude Code-specific fields OpenCode may ignore
        for key in ["disable-model-invocation", "user-invocable",
                     "allowed-tools", "context", "agent", "mode"]:
            if key in fm:
                lines.append(f"{key}: {fm[key]}")

        lines.append("---")
        lines.append("")
        lines.append(translated_body)
        return "\n".join(lines)


# ──────────────────────────────────────────────────────────────
# Overwrite policy — per-item confirmation with accept-all
# ──────────────────────────────────────────────────────────────

class OverwritePolicy:
    """
    Manages overwrite decisions during migration.
    States:
        - ASK:      prompt user for each item
        - ALL:      overwrite everything without asking
        - SKIP_ALL: skip all existing items without asking
        - FORCE:    CLI --force flag, same as ALL but set upfront
    """

    ASK = "ask"
    ALL = "all"
    SKIP_ALL = "skip_all"
    FORCE = "force"

    def __init__(self, force: bool = False):
        self.state = self.FORCE if force else self.ASK

    def should_overwrite(self, name: str) -> bool:
        """Decide whether to overwrite an existing item. Returns True/False."""
        if self.state in (self.ALL, self.FORCE):
            return True
        if self.state == self.SKIP_ALL:
            return False

        # ASK state — prompt the user per item
        while True:
            try:
                answer = input(f"    {C.YELLOW}{t('overwrite_prompt', name=name)}{C.RESET}").strip().lower()
            except (EOFError, KeyboardInterrupt):
                self.state = self.SKIP_ALL
                return False

            if answer in ("y", "yes", "s", "si", "sí"):
                return True
            elif answer in ("n", "no"):
                return False
            elif answer in ("a", "all", "todos"):
                self.state = self.ALL
                return True
            elif answer in ("s", "skip", "saltar") and answer != "s":
                # Disambiguate "s" (Spanish yes) from "skip"
                self.state = self.SKIP_ALL
                return False
            elif answer == "skip":
                self.state = self.SKIP_ALL
                return False


# ──────────────────────────────────────────────────────────────
# Migration Manager — orchestrates the entire process
# ──────────────────────────────────────────────────────────────

class MigrationManager:

    def __init__(self, dry_run: bool = False, force: bool = False):
        self.dry_run = dry_run
        self.policy = OverwritePolicy(force=force)
        self.agents_migrated = 0
        self.agents_skipped = 0
        self.skills_migrated = 0
        self.skills_skipped = 0
        self.errors = 0

    def log(self, msg: str):
        """Append an entry to the migration log file."""
        ts = datetime.now().isoformat()
        prefix = t("dry_run_tag") if self.dry_run else ""
        with open(MIGRATION_LOG, "a") as f:
            f.write(f"{ts} {prefix}{msg}\n")

    def backup(self, path: Path):
        """Create a timestamped backup of a file or directory."""
        if not path.exists():
            return
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        if path.is_dir():
            dest = BACKUP_DIR / f"{path.name}_{ts}"
            shutil.copytree(path, dest)
        else:
            dest = BACKUP_DIR / f"{path.stem}_{ts}{path.suffix}"
            shutil.copy2(path, dest)
        self.log(f"Backup: {path} -> {dest}")

    # ── Phase 1: Agents ──

    def migrate_agent(self, agent: ClaudeAgent) -> bool:
        """Migrate a single agent. Returns True if migrated, False if skipped."""
        target = OPENCODE_AGENTS_PATHS[agent.scope] / f"{agent.name}.md"

        # Handle existing target
        if target.exists():
            if self.dry_run:
                print(f"    {C.YELLOW}! {t('already_exists', name=target.name)}{C.RESET}")
            else:
                if not self.policy.should_overwrite(target.name):
                    self.agents_skipped += 1
                    return False

        try:
            content = AgentEngine.convert(agent)
            if self.dry_run:
                print(f"    {C.CYAN}{t('dry_run_write', path=str(target))}{C.RESET}")
                print(f"    {C.DIM}({len(content)} bytes){C.RESET}")
                self.agents_migrated += 1
                return True

            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                self.backup(target)
            target.write_text(content, encoding="utf-8")
            self.log(f"Agent: {agent.filepath} -> {target}")
            self.agents_migrated += 1
            print(f"    {C.GREEN}✓ {t('migrated_agent', name=agent.name, path=str(target))}{C.RESET}")
            return True
        except Exception as e:
            print(f"    {C.RED}✗ {t('error_migrating', name=agent.name, err=str(e))}{C.RESET}")
            self.errors += 1
            return False

    def migrate_all_agents(self):
        """Migrate all discovered Claude Code agents."""
        agents = Scanner.scan_claude_agents()
        if not agents:
            print(f"\n  {C.YELLOW}{t('no_agents_found')}{C.RESET}")
            return
        print(f"\n  {C.BOLD}{t('migrating_agents', n=len(agents))}{C.RESET}\n")
        for a in agents:
            self.migrate_agent(a)

    def migrate_single_agent(self, name: str):
        """Migrate a specific agent by name."""
        agents = Scanner.scan_claude_agents()
        a = next((x for x in agents if x.name.lower() == name.lower()
                  or x.filepath.stem.lower() == name.lower()), None)
        if not a:
            print(f"\n  {C.RED}✗ {t('agent_not_found', name=name)}{C.RESET}")
            if agents:
                print(f"  {C.DIM}{t('available')}: {', '.join(x.name for x in agents)}{C.RESET}")
            return
        self.migrate_agent(a)

    # ── Phase 2: Skills ──

    def migrate_skill(self, skill: ClaudeSkill) -> bool:
        """Migrate a single skill directory. Returns True if migrated."""
        target_dir = OPENCODE_SKILLS_PATHS[skill.scope] / skill.directory.name

        # Handle existing target
        if target_dir.exists():
            if self.dry_run:
                print(f"    {C.YELLOW}! {t('already_exists', name=target_dir.name+'/')}{C.RESET}")
            else:
                if not self.policy.should_overwrite(target_dir.name + "/"):
                    self.skills_skipped += 1
                    return False

        try:
            converted_md = SkillEngine.convert(skill)

            if self.dry_run:
                print(f"    {C.CYAN}{t('dry_run_write', path=str(target_dir)+'/')}{C.RESET}")
                print(f"    {C.DIM}  SKILL.md ({len(converted_md)} bytes)"
                      f" + {len(skill.extra_files)} extra file(s){C.RESET}")
                self.skills_migrated += 1
                return True

            # Backup existing directory
            if target_dir.exists():
                self.backup(target_dir)

            # Create target and write converted SKILL.md
            target_dir.mkdir(parents=True, exist_ok=True)
            (target_dir / "SKILL.md").write_text(converted_md, encoding="utf-8")

            # Copy all extra files (scripts, references, assets, templates)
            copied = 0
            for extra in skill.extra_files:
                rel = extra.relative_to(skill.directory)
                dest = target_dir / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(extra, dest)
                copied += 1

            self.log(f"Skill: {skill.directory} -> {target_dir} ({copied + 1} files)")
            self.skills_migrated += 1
            print(f"    {C.GREEN}✓ {t('migrated_skill', name=skill.name, path=str(target_dir), n=copied+1)}{C.RESET}")
            return True
        except Exception as e:
            print(f"    {C.RED}✗ {t('error_migrating', name=skill.name, err=str(e))}{C.RESET}")
            self.errors += 1
            return False

    def migrate_all_skills(self):
        """Migrate all discovered Claude Code skills."""
        skills = Scanner.scan_claude_skills()
        if not skills:
            print(f"\n  {C.YELLOW}{t('no_skills_found')}{C.RESET}")
            return
        print(f"\n  {C.BOLD}{t('migrating_skills', n=len(skills))}{C.RESET}\n")
        for s in skills:
            self.migrate_skill(s)

    def migrate_single_skill(self, name: str):
        """Migrate a specific skill by name."""
        skills = Scanner.scan_claude_skills()
        s = next((x for x in skills if x.name.lower() == name.lower()
                  or x.directory.name.lower() == name.lower()), None)
        if not s:
            print(f"\n  {C.RED}✗ {t('skill_not_found', name=name)}{C.RESET}")
            if skills:
                print(f"  {C.DIM}{t('available')}: {', '.join(x.name for x in skills)}{C.RESET}")
            return
        self.migrate_skill(s)

    # ── Summary ──

    def print_summary(self):
        """Print migration results summary."""
        prefix = t("dry_run_tag") if self.dry_run else ""
        print(f"\n{C.BOLD}─── {prefix}{t('summary')} ───{C.RESET}")
        if self.agents_migrated or self.agents_skipped:
            print(f"\n  {C.BOLD}{t('phase1_agents')}{C.RESET}")
            print(f"    {C.GREEN}✓ {t('migrated')}: {self.agents_migrated}{C.RESET}")
            if self.agents_skipped:
                print(f"    {C.YELLOW}⚠ {t('skipped')}: {self.agents_skipped}{C.RESET}")
        if self.skills_migrated or self.skills_skipped:
            print(f"\n  {C.BOLD}{t('phase2_skills')}{C.RESET}")
            print(f"    {C.GREEN}✓ {t('migrated')}: {self.skills_migrated}{C.RESET}")
            if self.skills_skipped:
                print(f"    {C.YELLOW}⚠ {t('skipped')}: {self.skills_skipped}{C.RESET}")
        if self.errors:
            print(f"\n    {C.RED}✗ {t('errors')}: {self.errors}{C.RESET}")
        total = self.agents_migrated + self.skills_migrated
        if total == 0 and self.errors == 0 and not self.agents_skipped and not self.skills_skipped:
            print(f"  {C.DIM}{t('nothing_to_migrate')}{C.RESET}")


# ──────────────────────────────────────────────────────────────
# Sync status checker
# ──────────────────────────────────────────────────────────────

class SyncManager:

    @staticmethod
    def file_hash(fp: Path) -> str:
        """Hash the body of a markdown file (ignoring frontmatter)."""
        _, body = parse_frontmatter(fp.read_text(encoding="utf-8"))
        return hashlib.md5(body.encode()).hexdigest()[:12]

    @classmethod
    def sync_agents(cls):
        print(f"\n  {C.BOLD}{t('sync_agents')}{C.RESET}\n")
        cc = Scanner.scan_claude_agents()
        oc_names = {a.filepath.stem for a in Scanner.scan_opencode_agents()}
        if not cc:
            print(f"    {C.DIM}{t('no_cc_agents')}{C.RESET}")
            return
        for a in cc:
            matched = a.name in oc_names or a.filepath.stem in oc_names
            if matched:
                oc_path = None
                for p in [OPENCODE_AGENTS_PATHS["global"] / f"{a.name}.md",
                          OPENCODE_AGENTS_PATHS["global"] / f"{a.filepath.stem}.md",
                          OPENCODE_AGENTS_PATHS["project"] / f"{a.name}.md",
                          OPENCODE_AGENTS_PATHS["project"] / f"{a.filepath.stem}.md"]:
                    if p.exists():
                        oc_path = p
                        break
                if oc_path:
                    s = (f"{C.GREEN}✓ {t('sync_ok')}{C.RESET}"
                         if cls.file_hash(a.filepath) == cls.file_hash(oc_path)
                         else f"{C.YELLOW}⚠ {t('sync_desync')}{C.RESET}")
                else:
                    s = f"{C.YELLOW}⚠ {t('sync_path_missing')}{C.RESET}"
            else:
                s = f"{C.RED}✗ {t('sync_only_cc')}{C.RESET}"
            print(f"    {a.name:<28} {C.DIM}[{a.scope}]{C.RESET}  {s}")

    @classmethod
    def sync_skills(cls):
        print(f"\n  {C.BOLD}{t('sync_skills')}{C.RESET}\n")
        cc = Scanner.scan_claude_skills()
        oc_skills = Scanner.scan_opencode_skills()
        oc_names = {s.directory.name for s in oc_skills}
        if not cc:
            print(f"    {C.DIM}{t('no_cc_skills')}{C.RESET}")
            return
        for s in cc:
            dn = s.directory.name
            if dn in oc_names:
                oc_s = next((x for x in oc_skills if x.directory.name == dn), None)
                if oc_s:
                    st = (f"{C.GREEN}✓ {t('sync_ok')}{C.RESET}"
                          if cls.file_hash(s.skill_md_path) == cls.file_hash(oc_s.skill_md_path)
                          else f"{C.YELLOW}⚠ {t('sync_desync')}{C.RESET}")
                else:
                    st = f"{C.YELLOW}⚠ {t('sync_path_missing')}{C.RESET}"
            else:
                st = f"{C.RED}✗ {t('sync_only_cc')}{C.RESET}"
            info = f"{C.DIM}({s.total_files} files, {s.total_size_kb}KB){C.RESET}"
            print(f"    {s.name:<28} {C.DIM}[{s.scope}]{C.RESET}  {st}  {info}")

    @classmethod
    def show_all(cls):
        print(f"\n{C.BOLD}═══ {t('sync_header')} ═══{C.RESET}")
        cls.sync_agents()
        cls.sync_skills()


# ──────────────────────────────────────────────────────────────
# Display helpers
# ──────────────────────────────────────────────────────────────

def print_banner():
    print(f"""
{C.CYAN}╔══════════════════════════════════════════════════════════════╗
║      {C.BOLD}{t('banner_title')}{C.RESET}{C.CYAN}       ║
║       {t('banner_sub')}                    ║
╚══════════════════════════════════════════════════════════════╝{C.RESET}
""")


def display_agents(agents: list):
    if not agents:
        print(f"    {C.DIM}{t('no_agents_found')}{C.RESET}")
        return
    print(f"    {C.BOLD}{t('col_num'):<4} {t('col_name'):<25} {t('col_scope'):<9} "
          f"{t('col_model'):<12} {t('col_tools'):<28} {t('col_desc')}{C.RESET}")
    print(f"    {'─' * 105}")
    for i, a in enumerate(agents, 1):
        ts = ", ".join(a.tools[:4])
        if len(a.tools) > 4:
            ts += f" +{len(a.tools) - 4}"
        desc = (a.description[:38] + "...") if len(a.description) > 38 else a.description
        print(f"    {C.WHITE}{i:<4}{C.RESET} {C.CYAN}{a.name:<25}{C.RESET} "
              f"{C.DIM}{a.scope:<9}{C.RESET} {a.model:<12} "
              f"{C.YELLOW}{ts:<28}{C.RESET} {C.DIM}{desc}{C.RESET}")


def display_skills(skills: list):
    if not skills:
        print(f"    {C.DIM}{t('no_skills_found')}{C.RESET}")
        return
    print(f"    {C.BOLD}{t('col_num'):<4} {t('col_name'):<25} {t('col_scope'):<9} "
          f"{t('files_col'):<10} {t('size_col'):<10} {t('col_desc')}{C.RESET}")
    print(f"    {'─' * 105}")
    for i, s in enumerate(skills, 1):
        desc = (s.description[:40] + "...") if len(s.description) > 40 else s.description
        print(f"    {C.WHITE}{i:<4}{C.RESET} {C.MAGENTA}{s.name:<25}{C.RESET} "
              f"{C.DIM}{s.scope:<9}{C.RESET} {s.total_files:<10} "
              f"{C.YELLOW}{s.total_size_kb}KB{C.RESET}{'':>5} {C.DIM}{desc}{C.RESET}")
    # Show extra file tree
    for s in skills:
        if s.extra_files:
            print(f"\n    {C.DIM}📂 {s.name}/{C.RESET}")
            print(f"       {C.DIM}SKILL.md{C.RESET}")
            for ef in s.extra_files:
                print(f"       {C.DIM}{ef.relative_to(s.directory)}{C.RESET}")


def show_diff(content_orig: str, content_conv: str, label_orig: str, label_conv: str,
              extras: list = None, base_dir: Path = None):
    """Display a side-by-side diff of original vs converted content."""
    print(f"\n  {C.RED}{label_orig}{C.RESET}")
    lines = content_orig.split("\n")
    for line in lines[:25]:
        print(f"    {C.DIM}{line}{C.RESET}")
    r = len(lines) - 25
    if r > 0:
        print(f"    {C.DIM}{t('more_lines', n=r)}{C.RESET}")

    print(f"\n  {C.GREEN}{label_conv}{C.RESET}")
    lines = content_conv.split("\n")
    for line in lines[:25]:
        print(f"    {line}")
    r = len(lines) - 25
    if r > 0:
        print(f"    {C.DIM}{t('more_lines', n=r)}{C.RESET}")

    if extras and base_dir:
        print(f"\n  {C.BLUE}{t('diff_extras')}{C.RESET}")
        for ef in extras:
            sz = round(ef.stat().st_size / 1024, 1)
            print(f"    {C.DIM}📄 {ef.relative_to(base_dir)} ({sz}KB){C.RESET}")


def show_agent_diff(name: str):
    agents = Scanner.scan_claude_agents()
    a = next((x for x in agents if x.name.lower() == name.lower()
              or x.filepath.stem.lower() == name.lower()), None)
    if not a:
        print(f"  {C.RED}{t('agent_not_found', name=name)}{C.RESET}")
        return
    show_diff(
        a.filepath.read_text(encoding="utf-8"),
        AgentEngine.convert(a),
        t("diff_original"),
        t("diff_migrated"),
    )


def show_skill_diff(name: str):
    skills = Scanner.scan_claude_skills()
    s = next((x for x in skills if x.name.lower() == name.lower()
              or x.directory.name.lower() == name.lower()), None)
    if not s:
        print(f"  {C.RED}{t('skill_not_found', name=name)}{C.RESET}")
        return
    show_diff(
        s.skill_md_path.read_text(encoding="utf-8"),
        SkillEngine.convert(s),
        t("diff_original"),
        t("diff_migrated"),
        extras=s.extra_files,
        base_dir=s.directory,
    )


# ──────────────────────────────────────────────────────────────
# Interactive mode
# ──────────────────────────────────────────────────────────────

def interactive_mode():
    print_banner()
    while True:
        print(f"\n{C.BOLD}{t('menu_title')}{C.RESET}\n")
        print(f"  {C.CYAN}{t('menu_p1')}{C.RESET}")
        print(f"  {C.WHITE}1{C.RESET}) {t('menu_1')}")
        print(f"  {C.WHITE}2{C.RESET}) {t('menu_2')}")
        print(f"  {C.WHITE}3{C.RESET}) {t('menu_3')}")
        print(f"  {C.WHITE}4{C.RESET}) {t('menu_4')}")
        print()
        print(f"  {C.MAGENTA}{t('menu_p2')}{C.RESET}")
        print(f"  {C.WHITE}5{C.RESET}) {t('menu_5')}")
        print(f"  {C.WHITE}6{C.RESET}) {t('menu_6')}")
        print(f"  {C.WHITE}7{C.RESET}) {t('menu_7')}")
        print(f"  {C.WHITE}8{C.RESET}) {t('menu_8')}")
        print()
        print(f"  {C.BLUE}{t('menu_general')}{C.RESET}")
        print(f"  {C.WHITE}9{C.RESET}) {t('menu_9')}")
        print(f"  {C.WHITE}A{C.RESET}) {t('menu_a')}")
        print(f"  {C.WHITE}S{C.RESET}) {t('menu_s')}")
        print(f"  {C.WHITE}D{C.RESET}) {t('menu_d')}")
        print(f"  {C.WHITE}0{C.RESET}) {t('menu_0')}")

        try:
            ch = input(f"\n{C.BOLD}>{C.RESET} ").strip().upper()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{C.DIM}{t('goodbye')}{C.RESET}")
            break

        if ch == "1":
            print(f"\n  {C.BOLD}═══ {t('agents_header')} ═══{C.RESET}\n")
            display_agents(Scanner.scan_claude_agents())

        elif ch == "2":
            mgr = MigrationManager()
            mgr.migrate_all_agents()
            mgr.print_summary()

        elif ch == "3":
            agents = Scanner.scan_claude_agents()
            if agents:
                display_agents(agents)
                n = input(f"\n  {t('enter_name')}").strip()
                if n:
                    mgr = MigrationManager()
                    mgr.migrate_single_agent(n)
                    mgr.print_summary()

        elif ch == "4":
            agents = Scanner.scan_claude_agents()
            if agents:
                display_agents(agents)
                n = input(f"\n  {t('enter_name')}").strip()
                if n:
                    show_agent_diff(n)

        elif ch == "5":
            print(f"\n  {C.BOLD}═══ {t('skills_header')} ═══{C.RESET}\n")
            display_skills(Scanner.scan_claude_skills())

        elif ch == "6":
            mgr = MigrationManager()
            mgr.migrate_all_skills()
            mgr.print_summary()

        elif ch == "7":
            skills = Scanner.scan_claude_skills()
            if skills:
                display_skills(skills)
                n = input(f"\n  {t('enter_name')}").strip()
                if n:
                    mgr = MigrationManager()
                    mgr.migrate_single_skill(n)
                    mgr.print_summary()

        elif ch == "8":
            skills = Scanner.scan_claude_skills()
            if skills:
                display_skills(skills)
                n = input(f"\n  {t('enter_name')}").strip()
                if n:
                    show_skill_diff(n)

        elif ch == "9":
            print(f"\n  {C.BOLD}═══ {t('agents_header')} ═══{C.RESET}\n")
            display_agents(Scanner.scan_claude_agents())
            print(f"\n  {C.BOLD}═══ {t('skills_header')} ═══{C.RESET}\n")
            display_skills(Scanner.scan_claude_skills())

        elif ch == "A":
            mgr = MigrationManager()
            mgr.migrate_all_agents()
            mgr.migrate_all_skills()
            mgr.print_summary()

        elif ch == "S":
            SyncManager.show_all()

        elif ch == "D":
            mgr = MigrationManager(dry_run=True)
            mgr.migrate_all_agents()
            mgr.migrate_all_skills()
            mgr.print_summary()

        elif ch == "0":
            print(f"\n{C.DIM}{t('goodbye')}{C.RESET}")
            break


# ──────────────────────────────────────────────────────────────
# CLI entry point
# ──────────────────────────────────────────────────────────────

def main():
    global _LANG

    p = argparse.ArgumentParser(
        description="AgentMigrator — Migrate agents and skills from Claude Code to OpenCode",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                                # Interactive mode (English)
  %(prog)s --lang es                      # Interactive mode (Spanish)
  %(prog)s --scan                         # List agents
  %(prog)s --scan-skills                  # List skills
  %(prog)s --scan-all                     # List everything
  %(prog)s --migrate                      # Migrate agents
  %(prog)s --migrate-skills               # Migrate skills
  %(prog)s --migrate-all                  # Migrate everything
  %(prog)s --migrate code-reviewer        # Migrate specific agent
  %(prog)s --migrate-skills pdf           # Migrate specific skill
  %(prog)s --sync                         # Sync status
  %(prog)s --diff code-reviewer           # Agent diff
  %(prog)s --diff-skill pdf               # Skill diff
  %(prog)s --dry-run --migrate-all        # Simulate everything
  %(prog)s --migrate-all --force          # Overwrite all without asking
        """
    )

    p.add_argument("--lang", choices=["en", "es"], default="en",
                   help="UI language: en (default) or es")
    p.add_argument("--scan", action="store_true", help="Scan agents")
    p.add_argument("--scan-skills", action="store_true", help="Scan skills")
    p.add_argument("--scan-all", action="store_true", help="Scan everything")
    p.add_argument("--migrate", nargs="?", const="__ALL__", default=None,
                   help="Migrate agents (no arg = all, with name = specific)")
    p.add_argument("--migrate-skills", nargs="?", const="__ALL__", default=None,
                   help="Migrate skills (no arg = all, with name = specific)")
    p.add_argument("--migrate-all", action="store_true", help="Migrate everything")
    p.add_argument("--sync", action="store_true", help="Sync status")
    p.add_argument("--diff", metavar="NAME", help="Agent diff")
    p.add_argument("--diff-skill", metavar="NAME", help="Skill diff")
    p.add_argument("--dry-run", action="store_true", help="Simulate without writing")
    p.add_argument("--force", action="store_true",
                   help="Overwrite all existing items without asking")
    p.add_argument("--no-color", action="store_true", help="Disable colors")

    args = p.parse_args()

    # Set language
    _LANG = args.lang

    if args.no_color:
        C.disable()

    has = any([args.scan, args.scan_skills, args.scan_all,
               args.migrate, args.migrate_skills, args.migrate_all,
               args.sync, args.diff, args.diff_skill])

    if not has:
        interactive_mode()
        return

    print_banner()

    # Scans
    if args.scan or args.scan_all:
        print(f"  {C.BOLD}═══ {t('agents_header')} ═══{C.RESET}\n")
        a = Scanner.scan_claude_agents()
        display_agents(a)
        print(f"\n    {C.DIM}{t('total', n=len(a))}{C.RESET}")

    if args.scan_skills or args.scan_all:
        print(f"\n  {C.BOLD}═══ {t('skills_header')} ═══{C.RESET}\n")
        s = Scanner.scan_claude_skills()
        display_skills(s)
        print(f"\n    {C.DIM}{t('total', n=len(s))}{C.RESET}")

    # Migrations
    if args.migrate or args.migrate_all:
        mgr = MigrationManager(dry_run=args.dry_run, force=args.force)
        if args.migrate and args.migrate != "__ALL__":
            mgr.migrate_single_agent(args.migrate)
        else:
            mgr.migrate_all_agents()
        if args.migrate_all:
            mgr.migrate_all_skills()
        mgr.print_summary()

    elif args.migrate_skills:
        mgr = MigrationManager(dry_run=args.dry_run, force=args.force)
        if args.migrate_skills != "__ALL__":
            mgr.migrate_single_skill(args.migrate_skills)
        else:
            mgr.migrate_all_skills()
        mgr.print_summary()

    # Sync & Diffs
    if args.sync:
        SyncManager.show_all()
    if args.diff:
        show_agent_diff(args.diff)
    if args.diff_skill:
        show_skill_diff(args.diff_skill)


if __name__ == "__main__":
    main()
