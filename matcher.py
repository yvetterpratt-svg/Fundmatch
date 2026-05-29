import json, os, numpy as np, hashlib
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

EMBED_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
CHAT_MODEL  = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

_embedding_cache = {}

def load_grants(path="data/grants.json"):
    with open(path) as f:
        data = json.load(f)
    grants = []
    for sector in data["grant_sources"]:
        for source in sector["sources"]:
            source["sector_label"]   = sector["sector_label"]
            source["existing_partner"] = sector.get("existing_partner")
            source["alignment_notes"]  = sector.get("alignment_notes")
            source["warm_lead"]        = source.get("warm_lead", False)
            grants.append(source)
    return grants

def get_embedding(text):
    key = hashlib.md5(text.encode()).hexdigest()
    if key in _embedding_cache:
        return _embedding_cache[key]
    response = client.embeddings.create(model=EMBED_MODEL, input=text)
    _embedding_cache[key] = response.data[0].embedding
    return _embedding_cache[key]

def cosine_similarity(a, b):
    a, b = np.array(a), np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

def score_grant(grant, org_embedding):
    grant_text = f"{grant['name']} {grant.get('what_to_find', '')} {grant.get('alignment_notes', '')}"
    grant_embedding = get_embedding(grant_text)
    relevance = cosine_similarity(org_embedding, grant_embedding) * 100
    warm_bonus     = 20 if grant.get("warm_lead") else 0
    priority_bonus = {"high": 15, "medium": 5, "low": 0}.get(grant.get("priority", "low"), 0)
    total = min(round(relevance + warm_bonus + priority_bonus), 100)
    return total, round(relevance)

def explain_match(grant, org_profile):
    prompt = f"""In 2 sentences, explain why this grant source is a good match for this organisation.

Organisation: {org_profile['name']}
Mission: {org_profile['mission']}
Programs: {', '.join(org_profile['programs'])}

Grant source: {grant['name']}
Focus: {grant.get('what_to_find', '')}
Sector: {grant.get('sector_label', '')}
Existing partner: {grant.get('existing_partner', 'None')}
Warm lead: {grant.get('warm_lead', False)}

Be specific. If it is a warm lead, mention the existing relationship as an advantage."""
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=120
    )
    return response.choices[0].message.content.strip()

def generate_draft(grant, org_profile):
    prompt = f"""Write a 150-word grant application opening paragraph.

Organisation: {org_profile['name']}
Mission: {org_profile['mission']}
Programs: {', '.join(org_profile['programs'])}
Location: {org_profile['location']}

Applying to: {grant['name']}
Their focus: {grant.get('what_to_find', '')}
Sector: {grant.get('sector_label', '')}

Make it specific, warm and compelling. Highlight the alignment between the organisation's work and this funder's priorities. Do not use generic filler sentences."""
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=250
    )
    return response.choices[0].message.content.strip()

def match_grants(org_profile):
    grants = load_grants()
    org_text = f"{org_profile['mission']} {' '.join(org_profile['programs'])}"
    org_embedding = get_embedding(org_text)
    results = []
    for grant in grants:
        total, relevance = score_grant(grant, org_embedding)
        results.append({**grant, "total_score": total, "relevance_score": relevance})
    results.sort(key=lambda x: (not x["warm_lead"], -x["total_score"]))
    return results
