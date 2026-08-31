"""Backward-compatible shim for Groq judge client."""
from integrations.groq_client import adjudicate_safeguard as judge, classify_prompt_guard as prompt_guard
