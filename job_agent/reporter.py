from datetime import datetime
from pathlib import Path
from jinja2 import Environment, FileSystemLoader

TEMPLATE_DIR = Path(__file__).parent / "templates"
OUTPUT_PATH = Path(__file__).parent / "report.html"


def generate_report(jobs: list[dict], profile: dict) -> Path:
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("report.html.j2")
    html = template.render(
        jobs=jobs,
        profile=profile,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )
    OUTPUT_PATH.write_text(html, encoding="utf-8")
    print(f"[reporter] Report written to {OUTPUT_PATH}")
    return OUTPUT_PATH
