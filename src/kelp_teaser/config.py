"""Centralized configuration: paths, model IDs, branding, cost guardrails."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = REPO_ROOT / "prompts"
DATA_INPUTS_DIR = REPO_ROOT / "data" / "inputs"
DATA_OUTPUTS_DIR = REPO_ROOT / "data" / "outputs"

# API keys (None-tolerant; tools check and raise where required)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
LLAMA_CLOUD_API_KEY = os.getenv("LLAMA_CLOUD_API_KEY")
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY")

# Model IDs. Google retired gemini-2.5-* for new API keys in late 2026; these defaults
# are its recommended replacements. Override with KELP_MODEL_FAST / KELP_MODEL_SMART
# (e.g. KELP_MODEL_SMART=gemini-3.5-flash-lite for the cheapest possible run).
DEFAULT_MODEL_FAST = "gemini-3.5-flash-lite"  # Researcher, Classifier, Charts, Images, Anonymizer, Critic
DEFAULT_MODEL_SMART = "gemini-3.8-flash"  # Planner and Composer
MODEL_FAST = os.getenv("KELP_MODEL_FAST", DEFAULT_MODEL_FAST)
MODEL_SMART = os.getenv("KELP_MODEL_SMART", DEFAULT_MODEL_SMART)

# Cost guardrails (USD)
COST_SOFT_WARNING = 2.00
COST_HARD_ABORT = 5.00

# Retry policy. Retries feed the specific validation errors back to the model
# (see tools/llm.complete_json), so a third attempt meaningfully improves
# recovery from transient schema violations.
LLM_MAX_ATTEMPTS = 3

# Parallel composer fan-out cap
MAX_PARALLEL_SLIDES = 3

# Web search budget per Tavily query. Each hit triggers a Flash summarize
# call, so 3 queries × N hits = up to 3N extra Flash calls per run. Default
# is 1 so a fully-integrated run fits comfortably in free-tier Flash quota.
# Bump up to 3 on paid tier for richer Planner briefs.
WEB_SEARCH_MAX_RESULTS = int(os.getenv("KELP_WEB_SEARCH_MAX_RESULTS", "1"))
