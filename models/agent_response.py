"""
Agent response data models for the Agentic SAST Pipeline.

Defines the verdict types, individual agent verdicts, and the aggregated
consensus result produced by the multi-agent triage orchestration layer.
"""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from models.vulnerability import SeverityLevel

from typing import Optional


class VerdictType(str, Enum):
    """Possible verdicts an agent can assign to a finding."""

    TRUE_POSITIVE = "TRUE_POSITIVE"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    UNCERTAIN = "UNCERTAIN"


class AgentVerdict(BaseModel):
    """
    The assessment produced by a single triage agent for one finding.

    Attributes:
        agent_name: Identifier of the agent that produced this verdict.
        verdict: Classification of the finding.
        confidence: Confidence score between 0 and 100 (inclusive).
        reasoning: Free-text explanation supporting the verdict.
        exploit_scenario: Optional description of how the vulnerability
            could be exploited (populated for true positives).
        suggested_severity: The severity level the agent recommends.
        analysis_timestamp: UTC timestamp when the analysis completed.
    """

    model_config = ConfigDict(frozen=False)

    agent_name: str
    verdict: VerdictType
    confidence: int = Field(ge=0, le=100)
    reasoning: str
    exploit_scenario: Optional[str] = None
    suggested_severity: SeverityLevel
    analysis_timestamp: datetime


class ConsensusResult(BaseModel):
    """
    Aggregated consensus from multiple agent verdicts.

    Attributes:
        final_verdict: The combined verdict after aggregation.
        combined_confidence: Weighted or averaged confidence score.
        agent_verdicts: Mapping of agent name → individual verdict.
        aggregation_reasoning: Explanation of how the consensus was reached.
        is_unanimous: Whether all agents agreed on the same verdict.
        consensus_timestamp: UTC timestamp when consensus was finalised.
    """

    model_config = ConfigDict(frozen=False)

    final_verdict: VerdictType
    suggested_severity: SeverityLevel
    combined_confidence: int
    agent_verdicts: dict[str, AgentVerdict]
    aggregation_reasoning: str
    is_unanimous: bool
    consensus_timestamp: datetime
