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

import os
import sys
import time
from typing import Optional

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


def create_gemini_client() -> genai.Client:
    """Load the .env file and initialize the official Google Gemini client."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key or api_key == "inserisci_qui_la_tua_chiave_api":
        raise RuntimeError(t("missing_key"))

    return genai.Client(api_key=api_key)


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
    ) -> None:
        self.name = name
        self.role = role
        self.color = color
        self.icon = icon
        self.client = client
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.narrative_pause = narrative_pause

    def narrate(self, action: str) -> None:
        """
        Print the ongoing operation on screen in a storytelling style.
        Example:
          "Agent Gianni is observing the photograph with great curiosity..."
        """
        text = Text()
        text.append(f"{self.icon} ", style="bold")
        text.append(f"{t('agent_prefix')} {self.name}", style=f"bold {self.color}")
        text.append(f" {action}", style="white")
        console.print(text)

        if self.narrative_pause > 0:
            time.sleep(self.narrative_pause)

    def announce_start(self, mission: str) -> None:
        """Display an opening panel when the agent enters the scene."""
        console.print()
        console.print(
            Panel(
                f"[bold {self.color}]{t('agent')} {self.name}[/bold {self.color}] — [italic]{self.role}[/italic]\n"
                f"{t('mission')}: {mission}",
                border_style=self.color,
                expand=False,
            )
        )
        if self.narrative_pause > 0:
            time.sleep(self.narrative_pause)

    def announce_result(self, title: str, content: str) -> None:
        """Display the result produced by the agent in a clean panel."""
        console.print(
            Panel(
                content.strip(),
                title=f"{self.icon} {title}",
                border_style=self.color,
                padding=(1, 2),
            )
        )

    def introduce(self) -> None:
        """Educational helper to introduce the agents at startup."""
        self.narrate(t("bow", role=self.role))
