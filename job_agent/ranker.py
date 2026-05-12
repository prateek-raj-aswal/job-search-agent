import json
import os
import anthropic

def _keyword_filter(jobs: list[dict], profile: dict) -> list[dict]:
    skills = {s.lower() for s in profile.get("skills", [])}
    titles = {t.lower() for t in profile.get("target_titles", [])}

    passing = []
    for job in jobs:
        text = f"{job.get('title', '')} {job.get('description', '')}".lower()
        skill_hits = sum(1 for s in skills if s in text)
        title_hit = any(t in text for t in titles)
        if skill_hits >= 2 or title_hit:
            passing.append(job)

    print(f"[ranker] Keyword filter: {len(jobs)} -> {len(passing)} jobs")
    return passing


def _score_batch(jobs: list[dict], profile: dict) -> list[dict]:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    profile_text = json.dumps(profile, indent=2)

    # Cache the profile in the system prompt so repeated calls reuse the cache
    system = f"""You are a job-fit evaluator. Score each job against this candidate profile:

{profile_text}

For each job, respond with ONLY a JSON array where each element has:
{{"index": number, "score": number (1-10), "reason": string (max 15 words)}}"""

    jobs_text = "\n\n".join(
        f"[{i}] Title: {j.get('title')}\nCompany: {j.get('company')}\nDescription: {j.get('description', '')[:500]}"
        for i, j in enumerate(jobs)
    )

    try:
        resp = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=2048,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": f"Score these jobs:\n\n{jobs_text}"}],
        )
        scores = json.loads(resp.content[0].text)
        for entry in scores:
            idx = entry["index"]
            if 0 <= idx < len(jobs):
                jobs[idx]["score"] = entry["score"]
                jobs[idx]["reason"] = entry["reason"]
    except Exception as e:
        print(f"[ranker] Scoring error: {e}")
        for job in jobs:
            job.setdefault("score", 0)
            job.setdefault("reason", "scoring failed")

    return jobs


def rank_jobs(jobs: list[dict], profile: dict) -> list[dict]:
    candidates = _keyword_filter(jobs, profile)
    if not candidates:
        return []

    # Score in batches of 20 to stay within token limits
    batch_size = 20
    scored = []
    for i in range(0, len(candidates), batch_size):
        batch = candidates[i:i + batch_size]
        scored.extend(_score_batch(batch, profile))

    scored.sort(key=lambda j: j.get("score", 0), reverse=True)
    print(f"[ranker] Ranked {len(scored)} jobs")
    return scored
