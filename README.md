# 🏠 Mary's House — Grant Matcher Prototype

An AI-powered grant matching tool that ranks funding opportunities for Mary's House across legal, financial services, property/construction, and Rotary sectors.

---

## What it does

- Loads a curated grant sources database (JSON)
- Takes Mary's House's org profile as input (mission, programs, location)
- Uses OpenAI embeddings to score relevance between the org and each grant
- Boosts **warm leads** (existing supporters: Holding Redlich, Ord Minnett, Rotary) automatically
- Explains *why* each grant is a match using GPT-4o-mini
- Generates a draft application opening paragraph on demand

---

## Project structure

```
marys-house-grants/
├── app.py                  # Streamlit frontend
├── matcher.py              # AI scoring and OpenAI logic
├── data/
│   └── grants.json         # Grant sources database
├── .env                    # Your API keys (never commit this)
├── .env.example            # Template — copy to .env
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Clone or download the project

```bash
cd marys-house-grants
```

### 2. Create a virtual environment

```bash
python -m venv venv

# Mac/Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up your API key

```bash
cp .env.example .env
```

Open `.env` and replace `sk-your-openai-api-key-here` with your real key from [platform.openai.com/api-keys](https://platform.openai.com/api-keys).

### 5. Run the app

```bash
streamlit run app.py
```

Opens at **http://localhost:8501**

---

## How to use it

1. The sidebar is pre-filled with Mary's House's profile — adjust if needed
2. Click **Find grants**
3. Results appear ranked by match score, with warm leads pinned to the top
4. Expand any grant card to see:
   - Match score and AI relevance score
   - Why it matches (AI-generated)
   - Link to the funder's website
   - A **Generate draft application** button
5. Use the tabs to filter by **Warm leads** or **High priority**

---

## Scores explained

| Score | What it means |
|---|---|
| **Match score** | Combined score: AI relevance + warm lead bonus (+20) + priority rating |
| **AI relevance** | Raw OpenAI embedding similarity between org mission and grant focus |
| **Warm lead bonus** | +20 points if Mary's House has an existing relationship with the funder |

---

## Adding more grants

Edit `data/grants.json`. Each grant source needs at minimum:

```json
{
  "name": "Funder Name",
  "url": "https://funder.org/grants",
  "what_to_find": "What this funder offers",
  "grant_type": "foundation_grant",
  "priority": "high",
  "warm_lead": false
}
```

Set `"warm_lead": true` for any funder with an existing Mary's House relationship.

---

## Estimated running cost

| Action | Cost per session |
|---|---|
| Org + grant embeddings | ~$0.0005 |
| Match explanations (20 grants) | ~$0.04 |
| One draft application | ~$0.003 |
| **Total per full session** | **~$0.05** |

Costs are kept low by using `gpt-4o-mini` for text generation and `text-embedding-3-small` for embeddings. Both are configured in `.env`.

---

## Deploying (optional)

To share with Mary's House staff, deploy to [Streamlit Community Cloud](https://streamlit.io/cloud) for free:

1. Push the project to a GitHub repo (make sure `.env` is in `.gitignore`)
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Connect your repo and set `OPENAI_API_KEY` in the Streamlit secrets panel
4. Share the URL

---

## Next steps / roadmap

- [ ] Add real grant scraping (GrantConnect API, NSW Grants)
- [ ] Add deadline tracking and calendar alerts
- [ ] Store previous searches and results (SQLite)
- [ ] Add a "saved grants" list with export to CSV
- [ ] Build a full apply probability model with historical data
- [ ] Upgrade to React + FastAPI for a production-grade UI

---

## Requirements

- Python 3.9+
- OpenAI API key ([get one here](https://platform.openai.com/api-keys))
- Internet connection (for OpenAI API calls)
