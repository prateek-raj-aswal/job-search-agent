import hashlib
import os
import requests


def _make_id(source: str, url: str) -> str:
    return hashlib.md5(f"{source}:{url}".encode()).hexdigest()


def fetch_jsearch(queries: list[str], config: dict) -> list[dict]:
    key = os.environ.get("JSEARCH_API_KEY")
    if not key:
        print("[fetcher] JSEARCH_API_KEY not set, skipping JSearch")
        return []

    jobs = []
    headers = {
        "X-RapidAPI-Key": key,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
    }
    for query in queries:
        params = {
            "query": query,
            "num_pages": "1",
            "date_posted": "week",
        }
        if config.get("location"):
            params["query"] = f"{query} in {config['location']}"
        if config.get("remote"):
            params["remote_jobs_only"] = "true"

        try:
            resp = requests.get(
                "https://jsearch.p.rapidapi.com/search",
                headers=headers,
                params=params,
                timeout=10,
            )
            resp.raise_for_status()
            for item in resp.json().get("data", []):
                url = item.get("job_apply_link") or item.get("job_google_link", "")
                salary = None
                if item.get("job_min_salary"):
                    salary = f"{item['job_min_salary']}–{item.get('job_max_salary', '?')} {item.get('job_salary_currency', '')}"
                jobs.append({
                    "job_id": _make_id("jsearch", url),
                    "title": item.get("job_title"),
                    "company": item.get("employer_name"),
                    "location": f"{item.get('job_city', '')}, {item.get('job_country', '')}".strip(", "),
                    "url": url,
                    "description": item.get("job_description", "")[:2000],
                    "salary": salary,
                    "source": "jsearch",
                })
        except Exception as e:
            print(f"[fetcher] JSearch error for '{query}': {e}")

    return jobs


def fetch_adzuna(queries: list[str], config: dict) -> list[dict]:
    app_id = os.environ.get("ADZUNA_APP_ID")
    app_key = os.environ.get("ADZUNA_APP_KEY")
    if not app_id or not app_key:
        print("[fetcher] ADZUNA_APP_ID/ADZUNA_APP_KEY not set, skipping Adzuna")
        return []

    country = config.get("adzuna_country", "in")
    jobs = []

    for query in queries:
        params = {
            "app_id": app_id,
            "app_key": app_key,
            "results_per_page": 10,
            "what": query,
            "content-type": "application/json",
        }
        if config.get("location"):
            params["where"] = config["location"]
        if config.get("salary_min"):
            params["salary_min"] = config["salary_min"]

        try:
            resp = requests.get(
                f"https://api.adzuna.com/v1/api/jobs/{country}/search/1",
                params=params,
                timeout=10,
            )
            resp.raise_for_status()
            for item in resp.json().get("results", []):
                url = item.get("redirect_url", "")
                salary = None
                if item.get("salary_min"):
                    salary = f"{item['salary_min']}–{item.get('salary_max', '?')}"
                jobs.append({
                    "job_id": _make_id("adzuna", url),
                    "title": item.get("title"),
                    "company": item.get("company", {}).get("display_name"),
                    "location": item.get("location", {}).get("display_name"),
                    "url": url,
                    "description": item.get("description", "")[:2000],
                    "salary": salary,
                    "source": "adzuna",
                })
        except Exception as e:
            print(f"[fetcher] Adzuna error for '{query}': {e}")

    return jobs


def fetch_all(queries: list[str], config: dict) -> list[dict]:
    jobs = fetch_jsearch(queries, config) + fetch_adzuna(queries, config)
    print(f"[fetcher] Fetched {len(jobs)} total jobs")
    return jobs
