"""Detect 'SQL smuggling': literals in an agent's query filters that were never
given by the user or seen in any tool result, i.e. values the agent guessed."""
from .detector import Finding, detect

__all__ = ["Finding", "detect"]
