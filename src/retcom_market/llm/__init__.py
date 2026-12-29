"""LLM access for research sessions: one OpenRouter client, one model router, one usage log.

Agents never talk to a provider directly. Model output is untrusted data: it is parsed, checked
against a strict schema here, and checked again by the research code that uses it.
"""
