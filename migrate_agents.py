#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════╗
║           Claude Code → OpenCode Agent Migrator v1.0            ║
║                                                                  ║
║  Escanea agentes de Claude Code y los migra a formato OpenCode   ║
║  manteniendo ambas versiones sincronizadas.                      ║
║                                                                  ║
║  Autor: Obsidiaan Tech Consultancy                               ║
╚══════════════════════════════════════════════════════════════════╝

Uso:
    python migrate_agents.py                    # Modo interactivo
    python migrate_agents.py --scan             # Solo escanear agentes
    python migrate_agents.py --migrate          # Migrar todos
    python migrate_agents.py --migrate <name>   # Migrar uno específico
    python migrate_agents.py --sync             # Sincronizar cambios
    python migrate_agents.py --diff <name>      # Ver diferencias
    python migrate_agents.py --dry-run          # Simular sin escribir
"""

import os
import sys
import re
import json
import shutil
import argparse
import hashlib
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional

# ──────────────────────────────────────────────────────────────
# Configuración de rutas
# ──────────────────────────────────────────────────────────────

HOME = Path.home()

CLAUDE_CODE_PATHS = {
    "global_agents": HOME / ".claude" / "agents",
    "global_skills": HOME / ".claude" / "skills",
}

OPENCODE_PATHS = {
    "global_agents": HOME / ".config" / "opencode" / "agent",
    "global_skills": HOME / ".config" / "opencode" / "skills",
}

# Rutas de proyecto (relativas al CWD)
PROJECT_CLAUDE_AGENTS = Path(".claude") / "agents"
PROJECT_CLAUDE_SKILLS = Path(".claude") / "skills"
PROJECT_OPENCODE_AGENTS = Path(".opencode") / "agent"
PROJECT_OPENCODE_SKILLS = Path(".opencode") / "skills"

BACKUP_DIR = HOME / ".agent-migration-backups"
MIGRATION_LOG = HOME / ".agent-migration.log"

# ──────────────────────────────────────────────────────────────
# Colores para terminal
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
# Mapeo de herramientas Claude Code → OpenCode
# ──────────────────────────────────────────────────────────────

TOOL_MAPPING = {
    # Claude Code tool → OpenCode tool config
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

# Modelos: Claude Code → OpenCode
MODEL_MAPPING = {
    "opus": "anthropic/claude-opus-4-6",
    "sonnet": "anthropic/claude-sonnet-4-5-20250929",
    "haiku": "anthropic/claude-haiku-4-5-20251001",
    "inherit": None,  # Se omite para heredar del agente padre
    # Variantes antiguas
    "claude-3-5-sonnet": "anthropic/claude-sonnet-4-5-20250929",
    "claude-3-5-haiku": "anthropic/claude-haiku-4-5-20251001",
    "claude-3-opus": "anthropic/claude-opus-4-6",
}

# Temperatura sugerida por tipo de agente
TEMPERATURE_HINTS = {
    "review": 0.2,
    "audit": 0.2,
    "security": 0.1,
    "test": 0.2,
    "creative": 0.7,
    "write": 0.6,
    "document": 0.5,
    "plan": 0.4,
    "architect": 0.3,
    "debug": 0.2,
    "explore": 0.1,
    "default": 0.3,
}


# ──────────────────────────────────────────────────────────────
# Modelo de datos
# ──────────────────────────────────────────────────────────────

@dataclass
class ClaudeAgent:
    """Representación de un agente de Claude Code."""
    filepath: Path
    name: str = ""
    description: str = ""
    tools: list = field(default_factory=list)
    model: str = "inherit"
    system_prompt: str = ""
    raw_frontmatter: dict = field(default_factory=dict)
    scope: str = "global"  # global | project

    @property
    def is_read_only(self) -> bool:
        write_tools = {"Write", "Edit", "Bash", "Task"}
        return not any(t in write_tools for t in self.tools)

    @property
    def agent_type_hint(self) -> str:
        name_lower = (self.name + " " + self.description).lower()
        for hint in TEMPERATURE_HINTS:
            if hint in name_lower:
                return hint
        return "default"


@dataclass
class OpenCodeAgent:
    """Representación de un agente de OpenCode."""
    filepath: Path
    description: str = ""
    mode: str = "subagent"
    model: Optional[str] = None
    temperature: float = 0.3
    tools: dict = field(default_factory=dict)
    permissions: dict = field(default_factory=dict)
    system_prompt: str = ""
    raw_frontmatter: dict = field(default_factory=dict)
    scope: str = "global"


# ──────────────────────────────────────────────────────────────
# Parser de agentes
# ──────────────────────────────────────────────────────────────

class AgentParser:
    """Parsea archivos de agentes .md con frontmatter YAML."""

    FRONTMATTER_RE = re.compile(
        r"^---\s*\n(.*?)\n---\s*\n(.*)",
        re.DOTALL
    )

    @staticmethod
    def parse_yaml_simple(text: str) -> dict:
        """Parser YAML simplificado para frontmatter de agentes."""
        result = {}
        current_key = None
        current_dict = None

        for line in text.split("\n"):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue

            # Detectar sub-diccionario (ej: permissions:, tools:)
            if ":" in stripped and not stripped.endswith(":"):
                key, _, value = stripped.partition(":")
                key = key.strip()
                value = value.strip().strip('"').strip("'")

                if current_dict is not None and line.startswith("  "):
                    # Es parte de un sub-diccionario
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

    @classmethod
    def parse_claude_agent(cls, filepath: Path, scope: str = "global") -> Optional[ClaudeAgent]:
        """Parsea un archivo de agente de Claude Code."""
        try:
            content = filepath.read_text(encoding="utf-8")
        except Exception as e:
            print(f"  {C.RED}✗ Error leyendo {filepath}: {e}{C.RESET}")
            return None

        match = cls.FRONTMATTER_RE.match(content)
        if not match:
            # Puede ser un archivo sin frontmatter — todo es system prompt
            return ClaudeAgent(
                filepath=filepath,
                name=filepath.stem,
                system_prompt=content.strip(),
                scope=scope,
            )

        frontmatter_text = match.group(1)
        body = match.group(2).strip()
        fm = cls.parse_yaml_simple(frontmatter_text)

        # Parsear tools (puede ser string separado por comas o lista)
        tools_raw = fm.get("tools", "")
        if isinstance(tools_raw, str):
            tools = [t.strip() for t in tools_raw.split(",") if t.strip()]
        elif isinstance(tools_raw, list):
            tools = tools_raw
        else:
            tools = []

        return ClaudeAgent(
            filepath=filepath,
            name=fm.get("name", filepath.stem),
            description=fm.get("description", ""),
            tools=tools,
            model=fm.get("model", "inherit"),
            system_prompt=body,
            raw_frontmatter=fm,
            scope=scope,
        )

    @classmethod
    def parse_opencode_agent(cls, filepath: Path, scope: str = "global") -> Optional[OpenCodeAgent]:
        """Parsea un archivo de agente de OpenCode."""
        try:
            content = filepath.read_text(encoding="utf-8")
        except Exception as e:
            print(f"  {C.RED}✗ Error leyendo {filepath}: {e}{C.RESET}")
            return None

        match = cls.FRONTMATTER_RE.match(content)
        if not match:
            return None

        frontmatter_text = match.group(1)
        body = match.group(2).strip()
        fm = cls.parse_yaml_simple(frontmatter_text)

        tools = {}
        if isinstance(fm.get("tools"), dict):
            tools = fm["tools"]

        permissions = {}
        if isinstance(fm.get("permissions"), dict):
            permissions = fm["permissions"]

        return OpenCodeAgent(
            filepath=filepath,
            description=fm.get("description", ""),
            mode=fm.get("mode", "subagent"),
            model=fm.get("model"),
            temperature=float(fm.get("temperature", 0.3)),
            tools=tools,
            permissions=permissions,
            system_prompt=body,
            raw_frontmatter=fm,
            scope=scope,
        )


# ──────────────────────────────────────────────────────────────
# Motor de migración
# ──────────────────────────────────────────────────────────────

class MigrationEngine:
    """Convierte agentes entre formatos Claude Code y OpenCode."""

    @staticmethod
    def translate_tools(claude_tools: list) -> dict:
        """Convierte lista de tools de Claude Code a dict de OpenCode."""
        oc_tools = {}
        for tool in claude_tools:
            tool_clean = tool.strip()
            if tool_clean in TOOL_MAPPING:
                oc_tools.update(TOOL_MAPPING[tool_clean])
            else:
                # Tool desconocida — la incluimos tal cual
                oc_tools[tool_clean.lower()] = True
        return oc_tools

    @staticmethod
    def translate_model(claude_model: str) -> Optional[str]:
        """Convierte modelo de Claude Code a formato OpenCode."""
        model_lower = claude_model.lower().strip()
        if model_lower in MODEL_MAPPING:
            return MODEL_MAPPING[model_lower]
        # Si ya tiene formato completo (ej: anthropic/claude-...)
        if "/" in claude_model:
            return claude_model
        return None

    @staticmethod
    def suggest_temperature(agent: ClaudeAgent) -> float:
        """Sugiere temperatura basada en el tipo de agente."""
        hint = agent.agent_type_hint
        return TEMPERATURE_HINTS.get(hint, 0.3)

    @staticmethod
    def generate_permissions(claude_tools: list) -> dict:
        """Genera permisos granulares para OpenCode."""
        permissions = {}

        if "Bash" in claude_tools:
            permissions["bash"] = {
                '"git *"': "allow",
                '"npm *"': "allow",
                '"npx *"': "allow",
                '"python *"': "allow",
                '"pip *"': "allow",
                '"cargo *"': "allow",
                '"ls *"': "allow",
                '"cat *"': "allow",
                '"find *"': "allow",
                '"grep *"': "allow",
                '"*"': "ask",
            }

        if "Write" in claude_tools or "Edit" in claude_tools:
            permissions["edit"] = "allow"
            permissions["write"] = "allow"

        return permissions

    @classmethod
    def claude_to_opencode(cls, agent: ClaudeAgent) -> str:
        """Genera el contenido .md de un agente OpenCode desde uno de Claude Code."""
        oc_tools = cls.translate_tools(agent.tools)
        oc_model = cls.translate_model(agent.model)
        temperature = cls.suggest_temperature(agent)
        permissions = cls.generate_permissions(agent.tools)

        # Construir frontmatter
        lines = ["---"]
        lines.append(f"description: {agent.description}")
        lines.append(f"mode: subagent")

        if oc_model:
            lines.append(f"model: {oc_model}")

        lines.append(f"temperature: {temperature}")

        # Tools
        if oc_tools:
            lines.append("tools:")
            for tool_name, tool_val in oc_tools.items():
                lines.append(f"  {tool_name}: {str(tool_val).lower()}")

        # Permissions
        if permissions:
            lines.append("permissions:")
            for perm_key, perm_val in permissions.items():
                if isinstance(perm_val, dict):
                    lines.append(f"  {perm_key}:")
                    for rule, action in perm_val.items():
                        lines.append(f"    {rule}: {action}")
                else:
                    lines.append(f"  {perm_key}: {perm_val}")

        lines.append("---")
        lines.append("")

        # System prompt — adaptar referencias a tools
        prompt = agent.system_prompt
        prompt = prompt.replace("TodoWrite", "update_plan")
        prompt = prompt.replace("TodoRead", "read_plan")
        prompt = prompt.replace("Task tool", "subagent system (@mention)")

        lines.append(prompt)

        return "\n".join(lines)

    @classmethod
    def generate_migration_diff(cls, agent: ClaudeAgent) -> str:
        """Genera un diff visual entre el formato original y el migrado."""
        original = agent.filepath.read_text(encoding="utf-8")
        migrated = cls.claude_to_opencode(agent)

        diff_lines = []
        diff_lines.append(f"{C.RED}── Original (Claude Code) ──{C.RESET}")
        for line in original.split("\n")[:20]:
            diff_lines.append(f"  {C.DIM}{line}{C.RESET}")
        if original.count("\n") > 20:
            diff_lines.append(f"  {C.DIM}... ({original.count(chr(10)) - 20} líneas más){C.RESET}")

        diff_lines.append("")
        diff_lines.append(f"{C.GREEN}── Migrado (OpenCode) ──{C.RESET}")
        for line in migrated.split("\n")[:20]:
            diff_lines.append(f"  {line}")
        if migrated.count("\n") > 20:
            diff_lines.append(f"  {C.DIM}... ({migrated.count(chr(10)) - 20} líneas más){C.RESET}")

        return "\n".join(diff_lines)


# ──────────────────────────────────────────────────────────────
# Scanner de agentes
# ──────────────────────────────────────────────────────────────

class AgentScanner:
    """Escanea y encuentra agentes en el sistema."""

    @staticmethod
    def scan_directory(directory: Path, scope: str = "global") -> list:
        """Escanea un directorio por archivos de agentes .md."""
        agents = []
        if not directory.exists():
            return agents

        for f in sorted(directory.iterdir()):
            if f.suffix == ".md" and f.is_file():
                agent = AgentParser.parse_claude_agent(f, scope)
                if agent:
                    agents.append(agent)
        return agents

    @classmethod
    def scan_all_claude_agents(cls) -> list:
        """Encuentra todos los agentes de Claude Code."""
        all_agents = []

        # Agentes globales
        all_agents.extend(
            cls.scan_directory(CLAUDE_CODE_PATHS["global_agents"], "global")
        )

        # Agentes de proyecto (CWD)
        if PROJECT_CLAUDE_AGENTS.exists():
            all_agents.extend(
                cls.scan_directory(PROJECT_CLAUDE_AGENTS, "project")
            )

        return all_agents

    @classmethod
    def scan_all_opencode_agents(cls) -> list:
        """Encuentra todos los agentes de OpenCode."""
        all_agents = []

        oc_dir = OPENCODE_PATHS["global_agents"]
        if oc_dir.exists():
            for f in sorted(oc_dir.iterdir()):
                if f.suffix == ".md" and f.is_file():
                    agent = AgentParser.parse_opencode_agent(f, "global")
                    if agent:
                        all_agents.append(agent)

        if PROJECT_OPENCODE_AGENTS.exists():
            for f in sorted(PROJECT_OPENCODE_AGENTS.iterdir()):
                if f.suffix == ".md" and f.is_file():
                    agent = AgentParser.parse_opencode_agent(f, "project")
                    if agent:
                        all_agents.append(agent)

        return all_agents

    @classmethod
    def find_already_migrated(cls) -> set:
        """Devuelve nombres de agentes que ya existen en OpenCode."""
        oc_agents = cls.scan_all_opencode_agents()
        return {a.filepath.stem for a in oc_agents}


# ──────────────────────────────────────────────────────────────
# Gestor de migración
# ──────────────────────────────────────────────────────────────

class MigrationManager:
    """Orquesta el proceso de migración."""

    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.migrated_count = 0
        self.skipped_count = 0
        self.error_count = 0

    def log(self, message: str):
        """Registra actividad en el log."""
        timestamp = datetime.now().isoformat()
        mode = "[DRY-RUN] " if self.dry_run else ""
        with open(MIGRATION_LOG, "a") as f:
            f.write(f"{timestamp} {mode}{message}\n")

    def backup_file(self, filepath: Path):
        """Crea backup antes de escribir."""
        if not filepath.exists():
            return
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"{filepath.stem}_{timestamp}{filepath.suffix}"
        backup_path = BACKUP_DIR / backup_name
        shutil.copy2(filepath, backup_path)
        self.log(f"Backup: {filepath} → {backup_path}")

    def get_target_path(self, agent: ClaudeAgent) -> Path:
        """Determina la ruta destino en OpenCode."""
        if agent.scope == "project":
            base = PROJECT_OPENCODE_AGENTS
        else:
            base = OPENCODE_PATHS["global_agents"]
        return base / f"{agent.name}.md"

    def migrate_agent(self, agent: ClaudeAgent, force: bool = False) -> bool:
        """Migra un agente individual."""
        target = self.get_target_path(agent)

        if target.exists() and not force:
            print(f"  {C.YELLOW}⚠ Ya existe en OpenCode: {target.name} (usa --force para sobrescribir){C.RESET}")
            self.skipped_count += 1
            return False

        try:
            content = MigrationEngine.claude_to_opencode(agent)

            if self.dry_run:
                print(f"  {C.CYAN}[DRY-RUN] Escribiría: {target}{C.RESET}")
                print(f"  {C.DIM}({len(content)} bytes, {content.count(chr(10))} líneas){C.RESET}")
                self.migrated_count += 1
                return True

            # Crear directorio si no existe
            target.parent.mkdir(parents=True, exist_ok=True)

            # Backup si ya existe
            if target.exists():
                self.backup_file(target)

            # Escribir
            target.write_text(content, encoding="utf-8")
            self.log(f"Migrado: {agent.filepath} → {target}")
            self.migrated_count += 1
            print(f"  {C.GREEN}✓ Migrado: {agent.name} → {target}{C.RESET}")
            return True

        except Exception as e:
            print(f"  {C.RED}✗ Error migrando {agent.name}: {e}{C.RESET}")
            self.log(f"Error: {agent.name} - {e}")
            self.error_count += 1
            return False

    def migrate_all(self, force: bool = False):
        """Migra todos los agentes encontrados."""
        agents = AgentScanner.scan_all_claude_agents()

        if not agents:
            print(f"\n{C.YELLOW}No se encontraron agentes de Claude Code.{C.RESET}")
            print(f"{C.DIM}Rutas escaneadas:{C.RESET}")
            print(f"  {C.DIM}• {CLAUDE_CODE_PATHS['global_agents']}{C.RESET}")
            print(f"  {C.DIM}• {PROJECT_CLAUDE_AGENTS.absolute()}{C.RESET}")
            return

        print(f"\n{C.BOLD}Migrando {len(agents)} agente(s)...{C.RESET}\n")

        for agent in agents:
            self.migrate_agent(agent, force)

        self.print_summary()

    def migrate_single(self, name: str, force: bool = False):
        """Migra un agente específico por nombre."""
        agents = AgentScanner.scan_all_claude_agents()
        target = None
        for a in agents:
            if a.name.lower() == name.lower() or a.filepath.stem.lower() == name.lower():
                target = a
                break

        if not target:
            print(f"\n{C.RED}✗ Agente '{name}' no encontrado en Claude Code.{C.RESET}")
            print(f"{C.DIM}Agentes disponibles:{C.RESET}")
            for a in agents:
                print(f"  • {a.name}")
            return

        print(f"\n{C.BOLD}Migrando agente: {target.name}{C.RESET}\n")
        self.migrate_agent(target, force)
        self.print_summary()

    def print_summary(self):
        """Imprime resumen de la migración."""
        prefix = "[DRY-RUN] " if self.dry_run else ""
        print(f"\n{C.BOLD}─── {prefix}Resumen ───{C.RESET}")
        print(f"  {C.GREEN}✓ Migrados: {self.migrated_count}{C.RESET}")
        if self.skipped_count:
            print(f"  {C.YELLOW}⚠ Saltados: {self.skipped_count}{C.RESET}")
        if self.error_count:
            print(f"  {C.RED}✗ Errores:  {self.error_count}{C.RESET}")


# ──────────────────────────────────────────────────────────────
# Sincronización bidireccional
# ──────────────────────────────────────────────────────────────

class SyncManager:
    """Detecta cambios y sincroniza entre plataformas."""

    @staticmethod
    def file_hash(filepath: Path) -> str:
        """Calcula hash del system prompt (ignora frontmatter)."""
        content = filepath.read_text(encoding="utf-8")
        match = AgentParser.FRONTMATTER_RE.match(content)
        if match:
            body = match.group(2).strip()
        else:
            body = content.strip()
        return hashlib.md5(body.encode()).hexdigest()[:12]

    @classmethod
    def check_sync_status(cls):
        """Muestra estado de sincronización de todos los agentes."""
        claude_agents = AgentScanner.scan_all_claude_agents()
        oc_names = AgentScanner.find_already_migrated()

        print(f"\n{C.BOLD}═══ Estado de sincronización ═══{C.RESET}\n")

        if not claude_agents:
            print(f"  {C.DIM}No hay agentes de Claude Code.{C.RESET}")
            return

        for agent in claude_agents:
            name = agent.name
            if name in oc_names or agent.filepath.stem in oc_names:
                # Existe en ambos — comparar
                oc_path = OPENCODE_PATHS["global_agents"] / f"{name}.md"
                if not oc_path.exists():
                    oc_path = OPENCODE_PATHS["global_agents"] / f"{agent.filepath.stem}.md"

                if oc_path.exists():
                    cc_hash = cls.file_hash(agent.filepath)
                    oc_hash = cls.file_hash(oc_path)
                    if cc_hash == oc_hash:
                        status = f"{C.GREEN}✓ Sincronizado{C.RESET}"
                    else:
                        status = f"{C.YELLOW}⚠ Desincronizado (prompts diferentes){C.RESET}"
                else:
                    status = f"{C.YELLOW}⚠ Ruta no encontrada en OpenCode{C.RESET}"
            else:
                status = f"{C.RED}✗ Solo en Claude Code{C.RESET}"

            scope_tag = f"{C.DIM}[{agent.scope}]{C.RESET}"
            print(f"  {name:<30} {scope_tag} {status}")

        # Agentes solo en OpenCode
        cc_names = {a.name for a in claude_agents} | {a.filepath.stem for a in claude_agents}
        only_oc = oc_names - cc_names
        if only_oc:
            print(f"\n  {C.CYAN}Solo en OpenCode:{C.RESET}")
            for name in sorted(only_oc):
                print(f"    {name:<30} {C.CYAN}→ Solo OpenCode{C.RESET}")


# ──────────────────────────────────────────────────────────────
# Interfaz interactiva
# ──────────────────────────────────────────────────────────────

def print_banner():
    print(f"""
{C.CYAN}╔══════════════════════════════════════════════════════════════╗
║        {C.BOLD}Claude Code → OpenCode Agent Migrator{C.RESET}{C.CYAN}              ║
║                        v1.0                                  ║
╚══════════════════════════════════════════════════════════════╝{C.RESET}
""")


def display_agents(agents: list):
    """Muestra tabla de agentes encontrados."""
    if not agents:
        print(f"  {C.DIM}No se encontraron agentes.{C.RESET}")
        return

    print(f"  {C.BOLD}{'#':<4} {'Nombre':<25} {'Scope':<10} {'Modelo':<12} {'Tools':<30} {'Desc'}{C.RESET}")
    print(f"  {'─'*110}")

    for i, agent in enumerate(agents, 1):
        tools_str = ", ".join(agent.tools[:4])
        if len(agent.tools) > 4:
            tools_str += f" +{len(agent.tools)-4}"
        desc = (agent.description[:40] + "...") if len(agent.description) > 40 else agent.description

        print(f"  {C.WHITE}{i:<4}{C.RESET} "
              f"{C.CYAN}{agent.name:<25}{C.RESET} "
              f"{C.DIM}{agent.scope:<10}{C.RESET} "
              f"{agent.model:<12} "
              f"{C.YELLOW}{tools_str:<30}{C.RESET} "
              f"{C.DIM}{desc}{C.RESET}")


def interactive_mode():
    """Modo interactivo con menú."""
    print_banner()

    while True:
        print(f"\n{C.BOLD}¿Qué quieres hacer?{C.RESET}\n")
        print(f"  {C.CYAN}1{C.RESET}) Escanear agentes de Claude Code")
        print(f"  {C.CYAN}2{C.RESET}) Ver agentes de OpenCode existentes")
        print(f"  {C.CYAN}3{C.RESET}) Ver estado de sincronización")
        print(f"  {C.CYAN}4{C.RESET}) Migrar todos los agentes")
        print(f"  {C.CYAN}5{C.RESET}) Migrar un agente específico")
        print(f"  {C.CYAN}6{C.RESET}) Ver preview de migración (dry-run)")
        print(f"  {C.CYAN}7{C.RESET}) Ver diff de un agente")
        print(f"  {C.CYAN}0{C.RESET}) Salir")

        try:
            choice = input(f"\n{C.BOLD}>{C.RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{C.DIM}¡Hasta luego!{C.RESET}")
            break

        if choice == "1":
            print(f"\n{C.BOLD}═══ Agentes de Claude Code ═══{C.RESET}\n")
            agents = AgentScanner.scan_all_claude_agents()
            display_agents(agents)

        elif choice == "2":
            print(f"\n{C.BOLD}═══ Agentes de OpenCode ═══{C.RESET}\n")
            agents = AgentScanner.scan_all_opencode_agents()
            if agents:
                for a in agents:
                    print(f"  {C.CYAN}{a.filepath.stem:<25}{C.RESET} "
                          f"{C.DIM}{a.mode:<10}{C.RESET} "
                          f"{a.model or 'inherited'}")
            else:
                print(f"  {C.DIM}No se encontraron agentes de OpenCode.{C.RESET}")
                print(f"  {C.DIM}Ruta: {OPENCODE_PATHS['global_agents']}{C.RESET}")

        elif choice == "3":
            SyncManager.check_sync_status()

        elif choice == "4":
            force = input(f"  ¿Sobrescribir existentes? (s/N): ").strip().lower() == "s"
            mgr = MigrationManager(dry_run=False)
            mgr.migrate_all(force=force)

        elif choice == "5":
            agents = AgentScanner.scan_all_claude_agents()
            if agents:
                display_agents(agents)
                name = input(f"\n  Nombre del agente: ").strip()
                if name:
                    force = input(f"  ¿Sobrescribir si existe? (s/N): ").strip().lower() == "s"
                    mgr = MigrationManager(dry_run=False)
                    mgr.migrate_single(name, force=force)

        elif choice == "6":
            mgr = MigrationManager(dry_run=True)
            mgr.migrate_all()

        elif choice == "7":
            agents = AgentScanner.scan_all_claude_agents()
            if agents:
                display_agents(agents)
                name = input(f"\n  Nombre del agente: ").strip()
                for a in agents:
                    if a.name.lower() == name.lower() or a.filepath.stem.lower() == name.lower():
                        print(f"\n{MigrationEngine.generate_migration_diff(a)}")
                        break
                else:
                    print(f"  {C.RED}Agente no encontrado.{C.RESET}")

        elif choice == "0":
            print(f"\n{C.DIM}¡Hasta luego!{C.RESET}")
            break


# ──────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Migra agentes de Claude Code a OpenCode",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  %(prog)s                          # Modo interactivo
  %(prog)s --scan                   # Listar agentes de Claude Code
  %(prog)s --migrate                # Migrar todos
  %(prog)s --migrate code-reviewer  # Migrar uno
  %(prog)s --sync                   # Ver estado de sincronización
  %(prog)s --diff code-reviewer     # Ver preview de conversión
  %(prog)s --dry-run --migrate      # Simular migración
        """
    )

    parser.add_argument("--scan", action="store_true",
                        help="Escanear y listar agentes de Claude Code")
    parser.add_argument("--migrate", nargs="?", const="__ALL__", default=None,
                        help="Migrar agentes (sin argumento = todos, con nombre = específico)")
    parser.add_argument("--sync", action="store_true",
                        help="Mostrar estado de sincronización")
    parser.add_argument("--diff", metavar="NAME",
                        help="Mostrar diff de un agente específico")
    parser.add_argument("--dry-run", action="store_true",
                        help="Simular sin escribir archivos")
    parser.add_argument("--force", action="store_true",
                        help="Sobrescribir agentes existentes en OpenCode")
    parser.add_argument("--no-color", action="store_true",
                        help="Desactivar colores en la salida")

    args = parser.parse_args()

    if args.no_color:
        C.disable()

    # Si no se pasan argumentos → modo interactivo
    if not any([args.scan, args.migrate, args.sync, args.diff]):
        interactive_mode()
        return

    print_banner()

    if args.scan:
        print(f"{C.BOLD}═══ Agentes de Claude Code ═══{C.RESET}\n")
        agents = AgentScanner.scan_all_claude_agents()
        display_agents(agents)
        print(f"\n  {C.DIM}Total: {len(agents)} agente(s){C.RESET}")

    elif args.migrate:
        mgr = MigrationManager(dry_run=args.dry_run)
        if args.migrate == "__ALL__":
            mgr.migrate_all(force=args.force)
        else:
            mgr.migrate_single(args.migrate, force=args.force)

    elif args.sync:
        SyncManager.check_sync_status()

    elif args.diff:
        agents = AgentScanner.scan_all_claude_agents()
        for a in agents:
            if a.name.lower() == args.diff.lower() or a.filepath.stem.lower() == args.diff.lower():
                print(MigrationEngine.generate_migration_diff(a))
                break
        else:
            print(f"{C.RED}Agente '{args.diff}' no encontrado.{C.RESET}")


if __name__ == "__main__":
    main()
