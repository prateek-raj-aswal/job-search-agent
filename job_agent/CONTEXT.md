# Job Discovery Agent — Project Context

## What This Is
A task-automation AI agent that discovers and ranks job openings from multiple job sites (JSearch/LinkedIn, Adzuna), scores them against the user's resume using Claude, and outputs a ranked HTML report.

## Design Decisions (from grilling session)

| Decision | Choice | Rationale |
|---|---|---|
| Data sources | JSearch (RapidAPI) + Adzuna API | Legal, structured JSON, no anti-bot risk. JSearch covers LinkedIn/Indeed/Glassdoor. |
| User profile | Resume PDF parsed by Claude Sonnet (once) | Smarter than manual config; resume has all relevant info |
| Search queries | Claude-generated from resume + `config.yaml` overrides | Zero manual query writing by default, full control when needed |
| Ranking | Keyword pre-filter → Claude Haiku scores 1–10 with reason | Pre-filter cuts API cost; Haiku gives explainable scores cheaply |
| Storage | SQLite (`jobs.db`) | Single file, no server, full SQL deduplication |
| Execution | APScheduler (24h) + `--run-now` manual trigger | Daily fresh results without manual effort |
| Output | Styled HTML report (`report.html`) | No frontend complexity; opens in any browser |
| LLM | Sonnet for resume parsing, Haiku for ranking | Sonnet quality for one-time parse; Haiku speed/cost for per-run scoring |
| Stack | Python + raw Anthropic SDK | Linear pipeline; LangChain would add complexity without benefit |

## Pipeline

```
Resume PDF
    └─[Claude Sonnet]─> Profile dict (.profile_cache.json)
                             │
                     config.yaml overrides
                             │
                    Search queries (up to 5)
                             │
              ┌──────────────┴──────────────┐
         JSearch API                   Adzuna API
              └──────────────┬──────────────┘
                       Raw jobs list
                             │
                    Keyword pre-filter
                    (≥2 skill hits OR title match)
                             │
                   SQLite deduplication
                   (skip already-stored job_ids)
                             │
                  [Claude Haiku] Score 1-10
                  (batches of 20, profile cached)
                             │
                    Save to SQLite
                             │
                   Jinja2 HTML report
                   (sorted by score DESC)
```

## Project Structure

```
job_agent/
├── agent.py          # CLI entry point + APScheduler
├── parser.py         # Resume PDF -> profile dict (Claude Sonnet)
├── fetcher.py        # JSearch + Adzuna API calls -> normalized job list
├── ranker.py         # Keyword filter + Claude Haiku scoring
├── storage.py        # SQLite: init, dedup, save, query
├── reporter.py       # Jinja2 HTML report generation
├── config.yaml       # User overrides (location, remote, keywords, salary)
├── .env              # API keys (not committed)
├── .env.example      # API key template
├── requirements.txt  # Python dependencies
├── templates/
│   └── report.html.j2   # Bootstrap-styled report template
├── jobs.db           # SQLite database (created on first run)
├── report.html       # Generated report (created each run)
└── .profile_cache.json  # Cached resume profile (created on first --resume run)
```

## How to Run

```bash
# 1. Set up API keys
cp .env.example .env
# edit .env with real keys

# 2. First run — parse resume, fetch, rank, open report
python agent.py --resume path/to/resume.pdf

# 3. Subsequent runs (uses cached profile)
python agent.py --run-now

# 4. Run now + auto-schedule every 24h
python agent.py --resume resume.pdf --schedule
```

## API Keys Required

| Key | Source |
|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com |
| `JSEARCH_API_KEY` | rapidapi.com → JSearch API |
| `ADZUNA_APP_ID` | developer.adzuna.com (free tier) |
| `ADZUNA_APP_KEY` | developer.adzuna.com (free tier) |

## Dependencies

```
anthropic>=0.40.0      # Claude API (Sonnet + Haiku)
pdfplumber>=0.11.0     # Resume PDF text extraction
requests>=2.32.0       # HTTP calls to job APIs
pyyaml>=6.0            # config.yaml parsing
jinja2>=3.1.0          # HTML report templating
python-dotenv>=1.0.0   # .env file loading
apscheduler>=3.10.0    # 24h scheduling
```

## Key Implementation Notes

- **Deduplication key:** MD5 hash of `source:url` stored as `job_id` in SQLite
- **Prompt caching:** Haiku ranking uses `cache_control: ephemeral` on the system prompt (profile) to reduce cost on repeated runs
- **Batch scoring:** Jobs scored in batches of 20 to stay within Haiku token limits
- **Score badges:** HTML report colors scores green (≥7), orange (4–6), grey (<4)
- **Profile cache:** Parsed resume stored as `.profile_cache.json` — delete to re-parse
- **Description truncation:** Job descriptions capped at 2000 chars for fetch, 500 chars for scoring prompt
