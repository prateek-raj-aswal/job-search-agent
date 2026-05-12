import json
import os
import pdfplumber
import anthropic

SYSTEM_PROMPT = """You are a resume parser. Extract structured information from resume text.
Return ONLY valid JSON with this exact schema:
{
  "name": string,
  "current_title": string,
  "target_titles": [string],
  "skills": [string],
  "experience_years": number,
  "locations": [string],
  "education": string,
  "summary": string
}"""


def parse_resume(pdf_path: str) -> dict:
    with pdfplumber.open(pdf_path) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)

    if not text.strip():
        raise ValueError(f"Could not extract text from {pdf_path}")

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f"Parse this resume:\n\n{text}"}],
    )

    return json.loads(response.content[0].text)
