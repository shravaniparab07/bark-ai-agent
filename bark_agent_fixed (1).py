"""
Bark.com AI Lead Discovery & Evaluation Agent
Autonomous scraping + LLM scoring + personalized pitch generation
Using Groq API for LLM calls
"""

import asyncio
import json
import random
import re
import time
import os
import sys
from datetime import datetime
from dotenv import load_dotenv
import requests
from playwright.async_api import async_playwright

# ── Load .env ONCE at the top ──────────────────
load_dotenv()

BARK_EMAIL    = os.getenv("BARK_EMAIL", "your@email.com")
BARK_PASSWORD = os.getenv("BARK_PASSWORD", "yourpassword")
GROQ_API_KEY  = os.getenv("GROQ_API_KEY", "")

# ── Ideal Customer Profile ─────────────────────
ICP = """
You are evaluating leads for a high-end web development agency.
Ideal Customer Profile (ICP):
- Project type: Web development, e-commerce, SaaS, custom web apps, UI/UX design
- Budget: Above $2,000 (strong preference for $5,000+)
- Client type: Businesses, startups, established companies (NOT students or hobbyists)
- Scope: Full website builds, redesigns, complex functionality — NOT simple landing pages
- Red flags: Very low budget (<$500), vague requirements, "just a simple site", no timeline
Score 0.0 to 1.0 where 1.0 is a perfect ICP match.
"""

# ──────────────────────────────────────────────
# GROQ API CALLER
# ──────────────────────────────────────────────

def call_groq(prompt: str) -> str:
    """Call Groq API and return raw text response."""
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY is not set in your .env file")

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "llama-3.3-70b-versatile",  # current working Groq model
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
        "max_tokens": 1024
    }

    response = requests.post(url, headers=headers, json=payload)

    if not response.ok:
        print(f"  ❌ Groq API error {response.status_code}: {response.text}")
        response.raise_for_status()

    return response.json()["choices"][0]["message"]["content"].strip()


def extract_json(text: str) -> dict:
    """Strip markdown code fences and parse JSON safely."""
    cleaned = re.sub(r"```(?:json)?\s*", "", text).replace("```", "").strip()
    # Sometimes the model adds text before/after the JSON — extract just the object
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        return json.loads(match.group())
    return json.loads(cleaned)


# ──────────────────────────────────────────────
# PITCH GENERATOR
# ──────────────────────────────────────────────

def generate_pitch(lead: dict) -> str:
    """Generate personalized 3-paragraph pitch for high-score leads."""
    lead_text = f"{lead.get('title', '')}: {lead.get('description', lead.get('raw_text', ''))}"
    prompt = f"""Generate a 3-paragraph personalized pitch for this Bark.com lead.
Rules:
- Reference AT LEAST TWO specific details from the lead (budget, location, project type, timeline)
- Tone: Professional, conversational, human-written. NOT salesy or generic.
- Do NOT use phrases like "I hope this message finds you well"
- Output ONLY the pitch text. No JSON, no markdown, no subject line, no headers.

Lead details:
{lead_text}
"""
    return call_groq(prompt)


# ──────────────────────────────────────────────
# AI LEAD SCORER
# ──────────────────────────────────────────────

def score_lead(lead: dict, max_retries: int = 3) -> dict:
    """Score a lead against ICP and return enriched lead dict."""
    prompt = f"""{ICP}

Lead to evaluate:
Title: {lead.get('title', 'N/A')}
Description: {lead.get('description', 'N/A')}
Budget: {lead.get('budget', 'N/A')}
Location: {lead.get('location', 'N/A')}

Respond ONLY with a valid JSON object. No markdown, no explanation, no text outside the JSON.
Required fields:
{{
  "score": <float 0.0 to 1.0>,
  "reasoning": "<1-2 sentence explanation>",
  "key_signals": ["<signal1>", "<signal2>"],
  "red_flags": ["<flag1>"]
}}"""

    for attempt in range(max_retries):
        try:
            raw = call_groq(prompt)
            result = extract_json(raw)
            # Validate required fields exist
            if "score" not in result:
                raise ValueError("Missing 'score' in response")
            return {**lead, **result}

        except requests.exceptions.HTTPError as e:
            # Don't retry on 4xx errors (bad request, auth) — they won't fix themselves
            if e.response is not None and 400 <= e.response.status_code < 500:
                print(f"  ❌ Fatal API error, stopping retries: {e}")
                break
            # Retry on 5xx or network errors
            wait = (2 ** attempt) + random.uniform(0, 1)
            print(f"  ⏳ API error. Retry {attempt + 1}/{max_retries} in {wait:.1f}s")
            time.sleep(wait)

        except requests.exceptions.RequestException as e:
            if "429" in str(e):
                wait = (2 ** attempt) + random.uniform(0, 1)
                print(f"  ⏳ Rate limited. Retry {attempt + 1}/{max_retries} in {wait:.1f}s")
                time.sleep(wait)
            else:
                print(f"  ❌ Request error: {e}")
                break

        except (json.JSONDecodeError, ValueError) as e:
            print(f"  ⚠️  Parse failed on attempt {attempt + 1}: {e}")
            if attempt == max_retries - 1:
                return {
                    **lead,
                    "score": 0,
                    "reasoning": "Failed to parse API response",
                    "key_signals": [],
                    "red_flags": []
                }

    return {
        **lead,
        "score": 0,
        "reasoning": "API failed after retries",
        "key_signals": [],
        "red_flags": []
    }


# ──────────────────────────────────────────────
# HUMAN-LIKE BROWSER HELPERS
# ──────────────────────────────────────────────

async def human_delay(min_ms: int = 300, max_ms: int = 1200):
    await asyncio.sleep(random.uniform(min_ms / 1000, max_ms / 1000))

async def human_type(page, selector: str, text: str):
    await page.click(selector)
    await human_delay(200, 500)
    for char in text:
        await page.type(selector, char, delay=random.randint(60, 180))
    await human_delay(200, 400)

async def human_move_and_click(page, selector: str):
    element = await page.query_selector(selector)
    if element:
        box = await element.bounding_box()
        if box:
            x = box["x"] + box["width"] * random.uniform(0.3, 0.7)
            y = box["y"] + box["height"] * random.uniform(0.3, 0.7)
            await page.mouse.move(x + random.uniform(-5, 5), y + random.uniform(-3, 3))
            await human_delay(100, 300)
            await page.mouse.click(x, y)

async def random_scroll(page):
    scroll_amount = random.randint(200, 600)
    await page.evaluate(f"window.scrollBy(0, {scroll_amount})")
    await human_delay(400, 900)


# ──────────────────────────────────────────────
# SCRAPER
# ──────────────────────────────────────────────

async def login_to_bark(page):
    print("🌐 Navigating to Bark.com...")
    await page.goto("https://www.bark.com/en/gb/login/", wait_until="networkidle")
    await human_delay(1000, 2000)

    print("🔑 Logging in...")
    await human_type(page, 'input[name="email"], input[type="email"]', BARK_EMAIL)
    await human_delay(300, 700)
    await human_type(page, 'input[name="password"], input[type="password"]', BARK_PASSWORD)
    await human_delay(400, 800)
    await human_move_and_click(page, 'button[type="submit"], .login-btn, input[type="submit"]')

    await page.wait_for_load_state("networkidle")
    await human_delay(1500, 3000)

    if "login" in page.url:
        print("⚠️  Login may have failed — check credentials in .env")
    else:
        print(f"✅ Logged in! Redirected to: {page.url}")

async def navigate_to_leads(page):
    print("📋 Navigating to leads dashboard...")
    await human_delay(800, 1500)
    await page.goto("https://www.bark.com/en/gb/pro/responses/", wait_until="networkidle")
    await human_delay(1000, 2000)
    await random_scroll(page)

async def scrape_leads(page) -> list:
    print("🔍 Scraping lead listings...")
    await human_delay(500, 1000)

    try:
        await page.wait_for_selector(
            '.request-card, .lead-card, [class*="request"], [class*="lead"]',
            timeout=10000
        )
    except Exception:
        print("⚠️  No lead cards found with standard selectors — trying generic extraction")

    leads_raw = await page.evaluate("""
        () => {
            const leads = [];
            const cards = document.querySelectorAll(
                '.request-card, .lead-card, .buyer-request, [data-testid*="request"], [class*="RequestCard"]'
            );
            cards.forEach((card, i) => {
                if (i >= 15) return;
                const getText = (selectors) => {
                    for (const sel of selectors) {
                        const el = card.querySelector(sel);
                        if (el && el.innerText.trim()) return el.innerText.trim();
                    }
                    return "";
                };
                leads.push({
                    title: getText(['.request-title', 'h2', 'h3', '.title', '[class*="title"]']),
                    description: getText(['.request-description', '.description', 'p', '[class*="description"]']),
                    budget: getText(['.budget', '[class*="budget"]', '[class*="price"]', '.cost']),
                    location: getText(['.location', '[class*="location"]', '.address']),
                    posted: getText(['.date', '.time', '[class*="date"]', '[class*="time"]']),
                    raw_text: card.innerText.trim().substring(0, 500)
                });
            });
            return leads;
        }
    """)

    leads = [l for l in leads_raw if l.get("title") or l.get("raw_text")]
    print(f"✅ Found {len(leads)} leads")
    return leads


# ──────────────────────────────────────────────
# MOCK DATA
# ──────────────────────────────────────────────

MOCK_LEADS = [
    {
        "title": "E-commerce Website for Custom Furniture Brand",
        "description": "We're a premium furniture startup looking to build a full Shopify-based e-commerce site with custom product configurator, 3D previews, and integrated CRM. We have branding assets ready. Timeline: 8 weeks.",
        "budget": "$8,000 - $12,000",
        "location": "New York, NY",
        "posted": "2 hours ago"
    },
    {
        "title": "Simple 5-page website for my portfolio",
        "description": "Student looking for a basic portfolio website. Nothing fancy, just HTML/CSS. Want it done cheaply.",
        "budget": "$150 - $300",
        "location": "Online",
        "posted": "5 hours ago"
    },
    {
        "title": "SaaS Dashboard & Backend for HR Platform",
        "description": "We're building an HR management SaaS product. Need React frontend dashboard, Node.js REST API, PostgreSQL DB, role-based access control, and Stripe billing integration. Seed-funded startup, looking for long-term technical partner.",
        "budget": "$15,000 - $25,000",
        "location": "San Francisco, CA",
        "posted": "1 day ago"
    },
    {
        "title": "Redesign our outdated law firm website",
        "description": "Our law firm website is 10 years old and looks terrible on mobile. We need a modern, trustworthy redesign with attorney bios, practice area pages, contact forms, and Google reviews integration. We get ~2000 visitors/month.",
        "budget": "$3,500 - $5,000",
        "location": "Chicago, IL",
        "posted": "3 hours ago"
    },
    {
        "title": "WordPress blog setup",
        "description": "Just need someone to install WordPress and a free theme for my personal hobby blog about gardening.",
        "budget": "$50 - $100",
        "location": "Remote",
        "posted": "1 hour ago"
    },
    {
        "title": "Custom Booking Platform for Medical Clinic",
        "description": "Multi-location medical clinic needs a custom patient booking system with doctor availability calendars, appointment reminders via SMS/email, insurance pre-verification form, and EHR API integration. HIPAA compliance required.",
        "budget": "$20,000 - $40,000",
        "location": "Boston, MA",
        "posted": "6 hours ago"
    },
]


# ──────────────────────────────────────────────
# MAIN ORCHESTRATOR
# ──────────────────────────────────────────────

async def run_agent(use_mock: bool = True) -> dict:
    results = {
        "run_timestamp": datetime.now().isoformat(),
        "mode": "mock" if use_mock else "live",
        "leads_found": 0,
        "leads_qualified": 0,
        "leads": []
    }

    if use_mock:
        print("🎭 Running in MOCK mode (no login required)\n")
        raw_leads = MOCK_LEADS
    else:
        print("🚀 Running in LIVE mode — launching browser...")
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=False,
                args=["--no-sandbox", "--disable-blink-features=AutomationControlled"]
            )
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                viewport={"width": 1366, "height": 768}
            )
            page = await context.new_page()
            await page.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', { get: () => undefined }); "
                "window.chrome = { runtime: {} };"
            )
            await login_to_bark(page)
            await navigate_to_leads(page)
            raw_leads = await scrape_leads(page)
            await browser.close()

    results["leads_found"] = len(raw_leads)

    print(f"🧠 Scoring {len(raw_leads)} leads with Groq...\n")
    for i, lead in enumerate(raw_leads, 1):
        title = lead.get("title", "Untitled")[:50]
        print(f"  [{i}/{len(raw_leads)}] Scoring: {title}...")
        scored = score_lead(lead)
        score = scored.get("score", 0)
        print(f"         Score: {score:.2f} — {scored.get('reasoning', '')}")

        if score > 0.8:
            print(f"         ✍️  Generating pitch...")
            scored["pitch"] = generate_pitch(scored)
            results["leads_qualified"] += 1

        results["leads"].append(scored)
        time.sleep(1)

    return results


# ──────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────

if __name__ == "__main__":
    use_mock = "--live" not in sys.argv

    results = asyncio.run(run_agent(use_mock=use_mock))

    output_file = f"leads_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n{'=' * 55}")
    print(f"✅ Agent complete!")
    print(f"   Leads found:     {results['leads_found']}")
    print(f"   Leads qualified: {results['leads_qualified']} (score > 0.8)")
    print(f"   Output saved:    {output_file}")
    print(f"{'=' * 55}\n")

    qualified = [l for l in results["leads"] if l.get("score", 0) > 0.8]
    if qualified:
        print("🎯 QUALIFIED LEADS & PITCHES:\n")
        for lead in qualified:
            print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            print(f"📌 {lead.get('title', 'N/A')}")
            print(f"💰 Budget: {lead.get('budget', 'N/A')}  |  Score: {lead.get('score', 0):.2f}")
            print(f"📍 {lead.get('location', 'N/A')}")
            print(f"💡 Reasoning: {lead.get('reasoning', 'N/A')}")
            if lead.get("key_signals"):
                print(f"✅ Signals: {', '.join(lead['key_signals'])}")
            if lead.get("red_flags"):
                print(f"🚩 Red flags: {', '.join(lead['red_flags'])}")
            print(f"\n📝 PITCH:\n{lead.get('pitch', 'No pitch generated')}")
            print()
    else:
        print("No leads qualified above 0.8 threshold.")
