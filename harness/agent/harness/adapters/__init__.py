"""Adapters for the shared tool session and validated response format."""
from .base import Adapter, AdapterResult, Job, Launch


def get_adapter(harness: str) -> Adapter:
    if harness == "vertex":
        from vertex_adapter import VertexAdapter
        return VertexAdapter()
    if harness == "qwen_agent":
        from .qwen import QwenAgentAdapter
        return QwenAgentAdapter()
    raise ValueError(f"unknown harness: {harness}")


__all__ = ["Adapter", "AdapterResult", "Job", "Launch", "get_adapter"]
