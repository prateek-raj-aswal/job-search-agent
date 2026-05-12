"""
Job Discovery Agent
Usage:
  python agent.py --resume resume.pdf            # parse resume, run once, open report
  python agent.py --resume resume.pdf --schedule # run once now, then every 24h
  python agent.py --run-now                      # run pipeline (resume already cached)
"""

import argparse
import json
import os
import sys
import webbrowser
from pathlib import Path
from dotenv import load_dotenv
import yaml

load_dotenv()

from storage import init_db, is_duplicate, save_jobs
from parser import parse_resume
from fetcher import fetch_all
from ranker import rank_jobs
from reporter import generate_report

PROFILE_CACHE = Path(__file__).parent / ".profile_cache.json"
CONFIG_PATH = Path(__file__).parent / "config.yaml"


def load_config() -> dict:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            return yaml.safe_load(f) or {}
    return {}


def load_or_parse_profile(resume_path: str | None) -> dict:
    if resume_path:
        print(f"[agent] Parsing resume: {resume_path}")
        profile = parse_resume(resume_path)
        PROFILE_CACHE.write_text(json.dumps(profile, indent=2))
        print(f"[agent] Profile cached to {PROFILE_CACHE}")
        return profile

    if PROFILE_CACHE.exists():
        return json.loads(PROFILE_CACHE.read_text())

    print("[agent] No resume provided and no cached profile found.")
    print("        Run with --resume <path> first.")
    sys.exit(1)


def generate_queries(profile: dict, config: dict) -> list[str]:
    queries = list(profile.get("target_titles", []))

    # Add skill-based queries
    top_skills = profile.get("skills", [])[:3]
    for skill in top_skills:
        queries.append(f"{skill} developer")

    # Apply config overrides
    extra = config.get("include_keywords", [])
    queries.extend(extra)

    exclude = config.get("exclude_keywords", [])
    queries = [q for q in queries if not any(e.lower() in q.lower() for e in exclude)]

    # Deduplicate and cap
    seen = set()
    unique = []
    for q in queries:
        if q.lower() not in seen:
            seen.add(q.lower())
            unique.append(q)

    print(f"[agent] Search queries: {unique[:5]}")
    return unique[:5]


def run_pipeline(resume_path: str | None = None):
    config = load_config()
    profile = load_or_parse_profile(resume_path)
    queries = generate_queries(profile, config)

    raw_jobs = fetch_all(queries, config)

    new_jobs = [j for j in raw_jobs if not is_duplicate(j["job_id"])]
    print(f"[agent] {len(new_jobs)} new jobs after deduplication")

    if not new_jobs:
        print("[agent] No new jobs to rank.")
        report_path = generate_report([], profile)
        webbrowser.open(report_path.as_uri())
        return

    ranked = rank_jobs(new_jobs, profile)
    save_jobs(ranked)

    report_path = generate_report(ranked, profile)
    webbrowser.open(report_path.as_uri())


def main():
    parser = argparse.ArgumentParser(description="Job Discovery Agent")
    parser.add_argument("--resume", help="Path to resume PDF (required on first run)")
    parser.add_argument("--run-now", action="store_true", help="Run pipeline immediately")
    parser.add_argument("--schedule", action="store_true", help="Run now and schedule every 24h")
    args = parser.parse_args()

    init_db()

    if args.schedule:
        from apscheduler.schedulers.blocking import BlockingScheduler

        print("[agent] Running pipeline now, then scheduling every 24h...")
        run_pipeline(args.resume)

        scheduler = BlockingScheduler()
        scheduler.add_job(run_pipeline, "interval", hours=24)
        print("[agent] Scheduler started. Press Ctrl+C to stop.")
        try:
            scheduler.start()
        except KeyboardInterrupt:
            print("[agent] Scheduler stopped.")
    else:
        run_pipeline(args.resume)


if __name__ == "__main__":
    main()
