"""
Agents package for the Agentic SAST Pipeline.

Re-exports the core agent classes and the consensus engine so that
downstream code can simply do::

    from agents import BaseAgent, OpenAIAgent, ClaudeAgent, ConsensusEngine
"""

from agents.base import BaseAgent
from agents.claude_agent import ClaudeAgent
from agents.consensus import ConsensusEngine
from agents.openai_agent import OpenAIAgent
from agents.openrouter_agent import OpenRouterAgent

__all__ = [
    "BaseAgent",
    "ClaudeAgent",
    "ConsensusEngine",
    "OpenAIAgent",
    "OpenRouterAgent",
]
