"""Scoring engine for grant matching."""

import os
import json
import logging
import numpy as np
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

EMBED_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
CHAT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
MIN_ESCALATE_SCORE = int(os.getenv("MIN_ESCALATE_SCORE", 70))
MAX_AUTO_ARCHIVE_SCORE = int(os.getenv("MAX_AUTO_ARCHIVE_SCORE", 40))
DEADLINE_MIN_DAYS = int(os.getenv("DEADLINE_MIN_DAYS", 14))
WARM_LEAD_BONUS = int(os.getenv("WARM_LEAD_BONUS", 10))

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
_embedding_cache = {}


def get_embedding(text: str) -> List[float]:
    """Get embedding for text with caching."""
    key = hashlib.md5(text.encode()).hexdigest()
    if key in _embedding_cache:
        return _embedding_cache[key]
    
    response = client.embeddings.create(model=EMBED_MODEL, input=text)
    embedding = response.data[0].embedding
    _embedding_cache[key] = embedding
    return embedding


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Calculate cosine similarity between two vectors."""
    a, b = np.array(a), np.array(b)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def score_grant(grant: Dict, org_embedding: List[float]) -> Tuple[int, int, int, int]:
    """Score a grant against org profile.
    
    Returns:
        (fit_score, ai_relevance, eligibility, deadline)
    """
    grant_text = f"{grant.get('name', '')} {grant.get('description', '')} {grant.get('cause', '')}"
    grant_embedding = get_embedding(grant_text)
    ai_relevance = int(cosine_similarity(org_embedding, grant_embedding) * 50)
    
    eligibility = calculate_eligibility_score(grant)
    deadline_score = calculate_deadline_score(grant.get('deadline'))
    warm_bonus = WARM_LEAD_BONUS if grant.get('warm_lead', False) else 0
    fit_score = min(ai_relevance + eligibility + deadline_score + warm_bonus, 100)
    
    return fit_score, ai_relevance, eligibility, deadline_score


def calculate_eligibility_score(grant: Dict) -> int:
    """Calculate eligibility score (0-30)."""
    score = 0
    if grant.get('grant_type') in ['government', 'foundation', 'nonprofit']:
        score += 10
    cause = grant.get('cause', '').lower()
    if any(term in cause for term in ['domestic_violence', 'womens_safety', 'community_support']):
        score += 10
    score += 10
    return min(score, 30)


def calculate_deadline_score(deadline: Optional[datetime]) -> int:
    """Calculate deadline score (0-10)."""
    if not deadline:
        return 5
    days_remaining = (deadline - datetime.utcnow()).days
    if days_remaining >= DEADLINE_MIN_DAYS:
        return 10
    elif days_remaining >= 7:
        return 7
    elif days_remaining >= 0:
        return 3
    else:
        return 0


def explain_match(grant: Dict, org_profile: Dict) -> str:
    """Generate AI explanation for why grant matches org."""
    prompt = f"""In 2 sentences, explain why this grant source is a good match for this organisation.

Organisation: {org_profile.get('name', "Mary's House")}
Mission: {org_profile.get('mission', '')}
Programs: {', '.join(org_profile.get('programs', []))}

Grant: {grant.get('name', '')}
Description: {grant.get('description', '')}
Cause: {grant.get('cause', '')}
Funder: {grant.get('funder_name', '')}
Warm lead: {grant.get('warm_lead', False)}

Be specific. If it is a warm lead, mention the existing relationship."""

    try:
        response = client.chat.completions.create(
            model=CHAT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=120,
            temperature=0.7
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Error generating explanation: {e}")
        return "Unable to generate explanation at this time."


def generate_draft(grant: Dict, org_profile: Dict) -> str:
    """Generate draft grant application opening."""
    prompt = f"""Write a 150-word grant application opening paragraph.

Organisation: {org_profile.get('name', "Mary's House")}
Mission: {org_profile.get('mission', '')}
Programs: {', '.join(org_profile.get('programs', []))}
Location: {org_profile.get('location', 'NSW')}

Applying to: {grant.get('name', '')}
Funder: {grant.get('funder_name', '')}
Focus: {grant.get('description', '')}
Cause: {grant.get('cause', '')}

Make it specific, warm and compelling. Highlight alignment. No generic filler."""

    try:
        response = client.chat.completions.create(
            model=CHAT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=250,
            temperature=0.7
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Error generating draft: {e}")
        return "Unable to generate draft at this time."


def score_grants(grants: List[Dict], org_profile: Dict) -> List[Dict]:
    """Score all grants against org profile."""
    org_text = f"{org_profile.get('mission', '')} {' '.join(org_profile.get('programs', []))}"
    org_embedding = get_embedding(org_text)
    
    results = []
    for grant in grants:
        fit_score, ai_rel, elig, deadline = score_grant(grant, org_embedding)
        grant_with_scores = {
            **grant,
            'fit_score': fit_score,
            'ai_relevance_score': ai_rel,
            'eligibility_score': elig,
            'deadline_score': deadline,
        }
        results.append(grant_with_scores)
    
    results.sort(key=lambda x: (-x['fit_score'], not x.get('warm_lead', False)))
    return results