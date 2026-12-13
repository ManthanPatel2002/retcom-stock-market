"""Chat specialists: typed, deterministic adapters over the existing analysis code.

Each adapter takes data loaded by the caller and returns one ``specialist-result.v1``
(``contract.py``). No adapter calls an LLM, a database, the network, or another specialist
(except ``fundtech``, which reads the two results it is given)."""
