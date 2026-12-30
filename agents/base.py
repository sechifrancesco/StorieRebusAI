"""
Step 2: Shared base class for all agents and on-screen narrator.

Every agent in this project (Gianni, Wilson, and Pablo) inherits from `BaseAgent`.
This gives all agents:
  - a distinctive name, role, color, and icon;
  - the `narrate(...)` method that prints what the agent is doing on screen
    like a chapter of a fairy tale;
  - a shared connection to the official Google Gemini client (`google-genai`).
"""

from __future__ import annotations

from dataclasses import dataclass
import os
import sys
import time
from typing import Callable, Optional

from dotenv import load_dotenv
from google import genai
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from utils.i18n import t

# Shared console used across the project for formatted, readable terminal output.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
console = Console()


@dataclass(frozen=True)
class AgentEvent:
    """Structured narrative event emitted by an agent during execution."""

    agent: str
    icon: str
    color: str
    kind: str  # "start", "narrate", "result"
    message: str = ""
    title: str = ""
    content: str = ""


def create_gemini_client(api_key: Optional[str] = None) -> genai.Client:
    """
    Initialize the official Google Gemini client.
    Uses `api_key` in memory if provided; otherwise loads `GEMINI_API_KEY` from `.env`.
    Uses the Gemini Developer API by default, or Vertex AI if `GOOGLE_GENAI_USE_VERTEXAI=true`.
    """
    resolved_key = (api_key or "").strip()
    if not resolved_key:
        load_dotenv()
        resolved_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not resolved_key or resolved_key == "inserisci_qui_la_tua_chiave_api":
        raise RuntimeError(t("missing_key"))

    use_vertexai = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").strip().lower() in ("true", "1")
    if use_vertexai:
        return genai.Client(api_key=resolved_key, vertexai=True)
    return genai.Client(api_key=resolved_key)


class BaseAgent:
    """Base class for Gemini agents that narrate their own work."""

    def __init__(
        self,
        name: str,
        role: str,
        color: str,
        icon: str,
        client: Optional[genai.Client] = None,
        model: Optional[str] = None,
        narrative_pause: float = 0.4,
        on_event: Optional[Callable[[AgentEvent], None]] = None,
        emit_console: bool = True,
    ) -> None:
        self.name = name
        self.role = role
        self.color = color
        self.icon = icon
        self.client = client
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.narrative_pause = narrative_pause
        self.on_event = on_event
        self.emit_console = emit_console

    def _emit_event(self, event: AgentEvent) -> None:
        if self.on_event is not None:
            self.on_event(event)

    def narrate(self, action: str) -> None:
        """
        Print the ongoing operation on screen in a storytelling style.
        Example:
          "Agent Gianni is observing the photograph with great curiosity..."
        """
        if self.emit_console:
            text = Text()
            text.append(f"{self.icon} ", style="bold")
            text.append(f"{t('agent_prefix')} {self.name}", style=f"bold {self.color}")
            text.append(f" {action}", style="white")
            console.print(text)

        self._emit_event(
            AgentEvent(
                agent=self.name,
                icon=self.icon,
                color=self.color,
                kind="narrate",
                message=f"{t('agent_prefix')} {self.name} {action}",
            )
        )

        if self.narrative_pause > 0:
            time.sleep(self.narrative_pause)

    def announce_start(self, mission: str) -> None:
        """Display an opening panel when the agent enters the scene."""
        if self.emit_console:
            console.print()
            console.print(
                Panel(
                    f"[bold {self.color}]{t('agent')} {self.name}[/bold {self.color}] — [italic]{self.role}[/italic]\n"
                    f"{t('mission')}: {mission}",
                    border_style=self.color,
                    expand=False,
                )
            )

        self._emit_event(
            AgentEvent(
                agent=self.name,
                icon=self.icon,
                color=self.color,
                kind="start",
                title=f"{t('agent')} {self.name} — {self.role}",
                message=f"{t('mission')}: {mission}",
            )
        )

        if self.narrative_pause > 0:
            time.sleep(self.narrative_pause)

    def announce_result(self, title: str, content: str) -> None:
        """Display the result produced by the agent in a clean panel."""
        if self.emit_console:
            console.print(
                Panel(
                    content.strip(),
                    title=f"{self.icon} {title}",
                    border_style=self.color,
                    padding=(1, 2),
                )
            )

        plain_content = Text.from_markup(content.strip()).plain
        self._emit_event(
            AgentEvent(
                agent=self.name,
                icon=self.icon,
                color=self.color,
                kind="result",
                title=title,
                content=plain_content,
            )
        )

    def introduce(self) -> None:
        """Educational helper to introduce the agents at startup."""
        self.narrate(t("bow", role=self.role))
