set shell := ["bash", "-cu"]

# Build data/sources.jsonl and data/items.jsonl and verify every verbatim quote against local sources
build:
    uv run python scripts/01_build_dataset.py

# Run local RTX 3090 pilot (continuous P(channel) + Qwen3-4B hidden CoT traces + ml-debug-eval audit)
probe-local:
    /workspace/2026/text-adventure-moral/.venv/bin/python scripts/02_run_local_eval.py

# Inspect latest run traces, recompute headline metrics, and check saturation/anomalies
audit run="results/local_v01":
    uv run python -m p_orwell.analyze {{run}}
