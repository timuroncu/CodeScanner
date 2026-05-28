"""
Repository data models for the Agentic SAST Pipeline.

Defines the structures used to represent a cloned repository, its file tree,
detected languages, and overall context passed through the pipeline stages.
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class FileNode(BaseModel):
    """
    Represents a single file discovered in the repository tree.

    Attributes:
        path: Relative path from the repository root.
        language: Detected programming language (None if unrecognised).
        size_bytes: File size in bytes.
        is_analyzable: Whether the file is eligible for static analysis.
    """

    model_config = ConfigDict(frozen=False)

    path: str
    language: Optional[str] = None
    size_bytes: int
    is_analyzable: bool


class RepositoryMetadata(BaseModel):
    """
    Core metadata captured at clone time for a target repository.

    Attributes:
        url: Remote URL used to clone the repository.
        name: Repository name (e.g. ``my-app``).
        owner: Repository owner or organisation.
        branch: Branch that was checked out.
        commit_hash: Full SHA of the HEAD commit at clone time.
        clone_path: Local filesystem path where the repo was cloned.
        languages: Mapping of language name → byte count (à la GitHub API).
        file_count: Total number of files in the repository.
        clone_timestamp: UTC timestamp when the clone completed.
    """

    model_config = ConfigDict(frozen=False)

    url: str
    name: str
    owner: str
    branch: str
    commit_hash: str
    clone_path: str
    languages: dict[str, int]
    file_count: int
    clone_timestamp: datetime


class RepositoryContext(BaseModel):
    """
    Aggregated context for a repository, combining metadata with the
    file tree and language summary.

    Attributes:
        metadata: Core repository metadata.
        file_tree: Flat list of :class:`FileNode` entries.
        detected_languages: Ordered list of language names found in the repo.
    """

    model_config = ConfigDict(frozen=False)

    metadata: RepositoryMetadata
    file_tree: list[FileNode]
    detected_languages: list[str]
