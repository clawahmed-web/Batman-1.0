"""Stable built-in assistant identities; independent of display names."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Profile:
    id: str
    display_name: str
    persona: str

DEFAULTS = (
    Profile('jarvis', 'JARVIS', 'Formal manager'),
    Profile('edith', 'EDITH', 'Playful communicator'),
    Profile('friday', 'FRIDAY', 'Practical productivity assistant'),
    Profile('ultron', 'ULTRON', 'Skeptical reviewer'),
    Profile('vision', 'VISION', 'Logical analyst'),
    Profile('karen', 'KAREN', 'Friendly scheduler'),
)

def defaults():
    return {p.id: p for p in DEFAULTS}
