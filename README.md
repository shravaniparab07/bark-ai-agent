# 🤖 Bark.com AI Lead Discovery Agent

A proof-of-concept AI agent that autonomously scrapes, scores, and pitches leads on Bark.com using Playwright for browser automation and Groq LLM for intelligent scoring and pitch generation.

---

## Architecture

```
Playwright (Browser Automation)
         ↓
    Bark.com Login → Navigate Dashboard → Scrape Lead Cards
         ↓
    Groq LLM (llama-3.3-70b-versatile) — ICP Scoring (0.0 → 1.0)
         ↓
    Score > 0.8? → Generate Personalized 3-Paragraph Pitch
         ↓
    JSON Output File
```

---

## Setup

**1. Clone this repo**
```bash
git clone https://github.com/shravaniparab07/bark-ai-agent.git
cd bark-ai-agent
```

**2. Install dependencies**
```bash
pip install -r requirements.txt
playwright install chromium
```

**3. Configure credentials**

Create a `.env` file in the project root:
```
BARK_EMAIL=your@email.com
BARK_PASSWORD=yourpassword
GROQ_API_KEY=your_groq_api_key
```

Get a free Groq API key at: https://console.groq.com

**4. Run in mock mode (demo — no login needed)**
```bash
python "bark_agent_fixed (1).py"
```

**5. Run in live mode (actual Bark.com scraping)**
```bash
python "bark_agent_fixed (1).py" --live
```

---

## What It Does

### 🕷️ Autonomous Scraping (Playwright)
- Logs into Bark.com with **human-like behavior**:
  - Random delays between keystrokes (60–180ms)
  - Mouse moves with slight random offsets before clicking
  - Random scroll amounts to simulate reading
  - Chromium launched with `webdriver` fingerprint masked
- Navigates to buyer requests / pro dashboard
- Extracts: Title, Description, Budget, Location from lead cards

### 🧠 AI Lead Scoring (Groq LLM)
- Each lead is evaluated against an **Ideal Customer Profile (ICP)**:
  - High-end web dev / SaaS / e-commerce projects
  - Budget > $2,000 (preference for $5,000+)
  - Business clients, not students/hobbyists
- Returns structured JSON: `score`, `reasoning`, `key_signals`, `red_flags`

### ✍️ Pitch Generation (Groq LLM)
- For leads with **score > 0.8**, auto-generates a 3-paragraph pitch
- References **≥2 specific details** from the lead (project type, budget, location, timeline)
- Conversational, non-salesy tone — reads like a human wrote it

---

## Output

Creates a timestamped JSON file: `leads_output_YYYYMMDD_HHMMSS.json`

```json
{
  "run_timestamp": "2026-03-23T14:30:00",
  "mode": "mock",
  "leads_found": 6,
  "leads_qualified": 4,
  "leads": [
    {
      "title": "SaaS Dashboard & Backend for HR Platform",
      "budget": "$15,000 - $25,000",
      "score": 0.95,
      "reasoning": "Seed-funded SaaS startup with clear technical scope and high budget",
      "key_signals": ["seed-funded", "long-term partner"],
      "red_flags": [],
      "pitch": "As a seed-funded startup..."
    }
  ]
}
```

---

## Bot Detection Mitigation

| Technique | Implementation |
|-----------|---------------|
| Random keystroke delays | 60–180ms per character |
| Mouse offset jitter | ±5px random before every click |
| Human scroll behavior | Random 200–600px scroll amounts |
| Action delays | 300–1200ms between major steps |
| User-agent spoofing | Real Chrome UA string |
| WebDriver masking | `navigator.webdriver = undefined` |
| Chrome object injection | `window.chrome = { runtime: {} }` |

---

## Tech Stack

- **Python 3.11**
- **Playwright** — browser automation
- **Groq API** (llama-3.3-70b-versatile) — LLM scoring & pitch generation
- **python-dotenv** — environment variable management

## Files

```
bark-ai-agent/
├── bark_agent_fixed (1).py   # Main agent script
├── requirements.txt          # Python dependencies
├── .gitignore                # Excludes .env and output files
└── README.md                 # This file
```
