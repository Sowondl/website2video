import asyncio
import os
import re
from dataclasses import dataclass, field
from typing import List

from playwright.async_api import async_playwright


@dataclass
class SiteData:
    url: str
    title: str = ""
    description: str = ""
    headings: List[str] = field(default_factory=list)
    body_text: str = ""
    brand_colors: List[str] = field(default_factory=list)
    logo_url: str = ""
    image_urls: List[str] = field(default_factory=list)
    screenshot_path: str = ""


def _rgb_to_hex(rgb_str: str) -> str:
    m = re.match(r"rgba?\((\d+),\s*(\d+),\s*(\d+)", rgb_str)
    if m:
        return f"#{int(m.group(1)):02x}{int(m.group(2)):02x}{int(m.group(3)):02x}"
    return ""


async def scrape_website(url: str, output_dir: str) -> SiteData:
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1920, "height": 1080})

        await page.goto(url, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)

        screenshot_path = os.path.join(output_dir, "screenshot.png")
        await page.screenshot(path=screenshot_path, full_page=False)

        title = await page.title()

        description = await page.evaluate("""() => {
            const m = document.querySelector(
                'meta[name="description"],meta[property="og:description"]');
            return m ? m.getAttribute('content') : '';
        }""")

        headings = await page.evaluate("""() =>
            [...document.querySelectorAll('h1,h2')]
            .map(h => h.innerText.trim()).filter(t => t).slice(0, 6)
        """)

        body_text = await page.evaluate("""() =>
            [...document.querySelectorAll('p,li')]
            .map(el => el.innerText.trim()).filter(t => t.length > 20)
            .slice(0, 10).join(' ')
        """)

        raw_colors = await page.evaluate("""() => {
            const counts = {};
            for (const el of document.querySelectorAll('*')) {
                const bg = getComputedStyle(el).backgroundColor;
                if (bg && bg !== 'rgba(0, 0, 0, 0)') counts[bg] = (counts[bg]||0) + 1;
            }
            return Object.entries(counts).sort((a,b)=>b[1]-a[1]).slice(0,8).map(e=>e[0]);
        }""")

        logo_url = await page.evaluate("""() => {
            for (const sel of [
                'header img','nav img','.logo img','[class*="logo"] img',
                'meta[property="og:image"]'
            ]) {
                const el = document.querySelector(sel);
                if (el) return el.tagName === 'META' ? el.content : (el.src || '');
            }
            return '';
        }""")

        image_urls = await page.evaluate("""() =>
            [...document.querySelectorAll('img')]
            .filter(i => i.naturalWidth > 200 && i.naturalHeight > 100)
            .map(i => i.src).filter(s => s && !s.startsWith('data:')).slice(0, 5)
        """)

        await browser.close()

    NEAR_WHITE = {"#ffffff", "#fefefe", "#fdfdfd", "#f9f9f9", "#f8f8f8", "#f5f5f5"}
    hex_colors = [_rgb_to_hex(c) for c in raw_colors if c]
    hex_colors = [c for c in hex_colors if c and c.lower() not in NEAR_WHITE]
    if not hex_colors:
        hex_colors = ["#1a1a2e", "#16213e"]

    return SiteData(
        url=url,
        title=title,
        description=description,
        headings=headings,
        body_text=body_text[:2000],
        brand_colors=hex_colors[:5],
        logo_url=logo_url,
        image_urls=image_urls,
        screenshot_path=screenshot_path,
    )
