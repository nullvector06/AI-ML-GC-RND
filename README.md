# kelp-teaser

[![CI](https://github.com/nullvector06/kelp-teaser/actions/workflows/ci.yml/badge.svg)](https://github.com/nullvector06/kelp-teaser/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**A multi-agent LangGraph pipeline that turns a company's data pack into a blind M&A teaser deck, with every number traceable to its source.**

Investment bankers write "blind teasers": short decks that pitch a company to buyers without naming it. Writing one means reading the data pack, pulling the right numbers, picking charts, scrubbing anything that identifies the company, and checking each claim. kelp-teaser does that end to end. It takes a folder of PDFs, spreadsheets or Markdown and produces:

- `teaser.pptx`: a 3-slide deck with native, editable PowerPoint charts
- `citations.docx`: a table that maps every claim on the slides to its source, with a verbatim quote

It started as a submission to the Kelp "Automated Deal Flow" hackathon (January 2026) and was then rebuilt from a fixed 4-slide script into the agent system described here.

## How it works

Nine specialised agents run as a LangGraph state machine. The three slides are composed in parallel.

```mermaid
flowchart LR
    A[Ingestor<br/>PDF · Excel · Markdown] --> B[Researcher<br/>Tavily web search]
    B --> C[SectorClassifier]
    C --> D[Planner<br/>codename + slide plan]
    D -->|Send| E1[Composer · slide 1]
    D -->|Send| E2[Composer · slide 2]
    D -->|Send| E3[Composer · slide 3]
    E1 & E2 & E3 --> F[Anonymizer]
    F --> G[Critic]
    G --> H[CitationTracker]
    H --> R[Render<br/>python-pptx · python-docx]
```

| Agent | Model | What it does |
|---|---|---|
| Ingestor | none | Parses the data pack into source-tagged facts (LlamaParse for PDFs, pandas for Excel). |
| Researcher | Flash | Adds public context from a Tavily web search and writes a brief for the Planner. |
| SectorClassifier | Flash | Picks one of 9 sectors (SaaS, Pharma, Manufacturing, …), which steers the layout. |
| Planner | Pro | Assigns a codename and decides which sections each slide gets and which visual each section uses (chart, KPI strip, metric tiles, quadrant, product grid, hero image, bullets). |
| Composer ×3 | Pro | Writes each slide in parallel. Calls **ChartDesigner** for charts (6 kinds) and **ImageCurator** (Pexels) for images. |
| Anonymizer | Flash | Scrubs the company name and other identifying terms the Planner flagged. |
| Critic | Flash + rules | Checks for name leaks and for claims whose `source_id` doesn't exist. |
| CitationTracker | none | Collects every claim and its source into the citations table. |

"Flash" and "Pro" are Gemini 2.5 Flash and Gemini 2.5 Pro. Set `KELP_MODEL_SMART=gemini-2.5-flash` to run everything on Flash.

## Design decisions

- **Citations are enforced by the type system, not by the prompt.** Every bullet, metric, chart and image is a Pydantic model with a required `source_id`. A model response that leaves one out fails validation, and `complete_json` retries with the exact validation error fed back to the model (up to 3 attempts).
- **Blind by construction.** The real company name is replaced by a codename at planning time, not just at the end. The Anonymizer and Critic are a second and third line of defence.
- **Dynamic layout instead of templates.** The Planner chooses sections and visuals per company and sector, so a SaaS company and a forging manufacturer get different decks.
- **Bounded cost.** A thread-safe `CostTracker` meters every call. It warns at $2 and aborts at $5, far above a normal run.
- **Prompts are data.** All seven prompts live in `prompts/*.md` as Jinja2 templates, so they can be tuned without touching code.
- **Everything is traceable.** Each agent's input and output is written to `intermediate/NN_<agent>.json`, plus a `trace.json` with timing and cost.

The full design, including what was deliberately left out, is in [docs/design.md](docs/design.md).

## Quick start

Requires Python 3.11+.

```bash
git clone https://github.com/nullvector06/kelp-teaser.git
cd kelp-teaser
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env               # then fill in the keys below
```

| Key | Used for | Required? |
|---|---|---|
| `GEMINI_API_KEY` | all LLM calls | yes |
| `TAVILY_API_KEY` | web research | recommended (skipped if missing) |
| `PEXELS_API_KEY` | hero images | optional (skipped if missing) |
| `LLAMA_CLOUD_API_KEY` | PDF inputs | only for PDFs |

Run it on one of the six sample data packs in `data/inputs/`:

```bash
kelp-teaser run data/inputs/Ksolves/
```

The output goes to `data/outputs/<company>_<run_id>/`: `teaser.pptx`, `citations.docx`, `trace.json`, and `intermediate/` with every agent's JSON.

Cost per deck, as measured during development: about $0.01–0.02 with everything on Gemini Flash (`KELP_MODEL_SMART=gemini-2.5-flash`), and about $0.20–0.40 with the default Pro model for the Planner and Composer.

## Tests

```bash
pytest -q              # 121 tests, no API keys or network needed
ruff check src tests
```

LLM calls are stubbed with canned responses (`tests/fixtures/stub_llm.py`). The renderers are tested against real `.pptx` and `.docx` files written to a temp folder, not mocks. CI runs both commands on Python 3.11 and 3.12.

## Project layout

```
src/kelp_teaser/
├── agents/     # one file per agent
├── graph/      # LangGraph state, wiring, parallel fan-out, trace writer
├── tools/      # Gemini client + cost tracking, Tavily, Pexels, LlamaParse, Excel
├── render/     # python-pptx deck and python-docx citations (no LLM)
├── schemas/    # Pydantic contracts between agents
└── cli.py      # `kelp-teaser run …`
prompts/        # Jinja2 prompt templates
data/inputs/    # six sample company data packs
docs/design.md  # design doc
```

## Known limitations

- Anonymization catches most identifying details but not all; on some runs the Critic still flags a residual leak in its report.
- Hero images are cover-fitted and can be cropped tightly.
- `llama-parse` is deprecated upstream. It's pinned below 0.7 and only loaded for PDF inputs; moving to the new `llama-cloud` SDK is the next maintenance task.

## License

Code: [MIT](LICENSE). The Kelp branding and the sample company data packs come from the hackathon and are included for demonstration only.
