import json
import re

from openai import AsyncOpenAI

from app.config import settings
from app.models import Scene, Storyboard
from app.pipeline.scraper import SiteData

_client = AsyncOpenAI(
    api_key=settings.openrouter_api_key,
    base_url=settings.openrouter_base_url,
)

_SYSTEM = (
    "You are a creative director specializing in product launch videos. "
    "Given website information, create a compelling 20-30 second storyboard. "
    "Output ONLY valid JSON — no markdown, no extra text."
)

_SCHEMA = """{
  "title": "string",
  "scenes": [
    {
      "index": 0,
      "duration": 4.0,
      "headline": "short punchy text, max 8 words",
      "body": "optional supporting text max 15 words, or empty string",
      "visual_description": "what appears visually",
      "layout": "one of: fullscreen_text | text_over_screenshot | split_text_image | logo_splash",
      "background": "#hexcolor or the literal string screenshot"
    }
  ],
  "caption": "2-3 sentence social media post, no hashtags"
}"""


async def generate_storyboard(site_data: SiteData) -> Storyboard:
    prompt = f"""Website: {site_data.url}
Title: {site_data.title}
Description: {site_data.description}
Key headings: {", ".join(site_data.headings[:4])}
Body copy: {site_data.body_text[:600]}
Brand colors: {", ".join(site_data.brand_colors[:3])}

Create a 5-7 scene storyboard for a 20-30 second launch video.
Make it specific to this product — not generic.
Scene 0: logo_splash layout, background = brand hex color.
Scenes 1 through (N-2): use layout text_over_screenshot or split_text_image, background = "screenshot". These scenes MUST set background to the literal string "screenshot".
Last scene: CTA with the site URL, fullscreen_text layout, background = brand hex color.
Total scene durations must sum to between 20 and 30 seconds.

Output JSON matching this schema exactly:
{_SCHEMA}"""

    response = await _client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": _SYSTEM},
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
        max_tokens=2000,
    )

    raw = response.choices[0].message.content.strip()
    raw = re.sub(r"^```[a-z]*\s*\n?", "", raw, flags=re.MULTILINE)
    raw = raw.strip("`").strip()

    data = json.loads(raw)
    scenes = [Scene(**s) for s in data["scenes"]]

    # Enforce: middle scenes must use screenshot background regardless of LLM output
    for i in range(1, len(scenes) - 1):
        s = scenes[i]
        if s.background != "screenshot":
            scenes[i] = s.model_copy(update={"background": "screenshot"})

    return Storyboard(
        title=data["title"],
        scenes=scenes,
        total_duration=sum(s.duration for s in scenes),
        caption=data["caption"],
    )
