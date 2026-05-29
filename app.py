"""Streamlit frontend for FundMatch."""

import streamlit as st
import os
from datetime import datetime
from sqlalchemy import create_engine, and_
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

from models import Base, OrgProfile, Grant, CrawlLog, GrantStatus
from matcher import score_grants, explain_match, generate_draft
from crawlers.grants_gov_au import GrantsGovAuCrawler
from crawlers.nsw_gov_au import NSWGovAuCrawler
from crawlers.dvnsw_org_au import DVNSWCrawler
from crawlers.lawcouncil_au import LawCouncilCrawler
from crawlers.fsc_org_au import FSCCrawler

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///fundmatch.db")
engine = create_engine(DATABASE_URL, echo=False)
Base.metadata.create_all(bind=engine)
SessionLocal = sessionmaker(bind=engine)

st.set_page_config(
    page_title="FundMatch — Mary's House",
    page_icon="🏠",
    layout="wide",
)

st.title("🏠 FundMatch — Mary's House")
st.caption("AI-powered grant research, eligibility scoring, and application drafting")

with st.sidebar:
    st.header("📋 Organisation Profile")
    db = SessionLocal()
    org_profile = db.query(OrgProfile).first()
    db.close()
    
    if org_profile is None:
        org_profile = {
            "name": "Mary's House",
            "mission": "Providing crisis shelter, support services and pathways to safety for women and children escaping domestic violence in NSW.",
            "programs": ["Crisis shelter", "Counselling", "Legal aid", "Housing support"],
            "location": "NSW",
        }
    else:
        org_profile = {
            "name": org_profile.name,
            "mission": org_profile.mission,
            "programs": org_profile.programs,
            "location": org_profile.location,
        }
    
    with st.expander("✏️ Edit Profile", expanded=False):
        org_profile["name"] = st.text_input("Organisation name", value=org_profile.get("name", "Mary's House"))
        org_profile["mission"] = st.text_area("Mission statement", value=org_profile.get("mission", ""), height=80)
        org_profile["programs"] = st.multiselect(
            "Programs",
            ["Crisis shelter", "Counselling", "Legal aid", "Housing support", "Children's programs"],
            default=org_profile.get("programs", [])
        )
        org_profile["location"] = st.selectbox("State", ["NSW", "VIC", "QLD", "WA", "SA"], index=0)
        
        if st.button("💾 Save Profile"):
            db = SessionLocal()
            existing = db.query(OrgProfile).first()
            if existing:
                existing.name = org_profile["name"]
                existing.mission = org_profile["mission"]
                existing.programs = org_profile["programs"]
                existing.location = org_profile["location"]
            else:
                existing = OrgProfile(**org_profile)
                db.add(existing)
            db.commit()
            db.close()
            st.success("✅ Profile saved!")
    
    st.divider()
    if st.button("🕷️  Crawl Now", type="primary", use_container_width=True):
        st.session_state.run_crawl = True
    st.caption("Crawl grants from 5 Australian sources")

if "run_crawl" in st.session_state and st.session_state.run_crawl:
    st.session_state.run_crawl = False
    with st.spinner("🕷️  Crawling grants..."):
        sources = [
            GrantsGovAuCrawler(),
            NSWGovAuCrawler(),
            DVNSWCrawler(),
            LawCouncilCrawler(),
            FSCCrawler(),
        ]
        total_new = 0
        db = SessionLocal()
        for crawler in sources:
            try:
                grants = crawler.crawl()
                new_count = 0
                for grant_data in grants:
                    existing = db.query(Grant).filter(
                        Grant.external_id == grant_data.external_id
                    ).first()
                    if not existing:
                        grant = Grant(
                            source=crawler.name,
                            external_id=grant_data.external_id,
                            name=grant_data.name,
                            funder_name=grant_data.funder_name,
                            url=grant_data.url,
                            description=grant_data.description,
                            cause=grant_data.cause,
                            deadline=grant_data.deadline,
                            grant_type=grant_data.grant_type,
                            warm_lead=grant_data.warm_lead,
                        )
                        db.add(grant)
                        new_count += 1
                db.commit()
                total_new += new_count
                st.success(f"✅ {crawler.name}: {new_count} new")
            except Exception as e:
                st.error(f"❌ {crawler.name}: {e}")
        db.close()

db = SessionLocal()
all_grants = db.query(Grant).filter(Grant.status != GrantStatus.ARCHIVED.value).all()
db.close()

if not all_grants:
    st.info("👈 Click **Crawl Now** to discover grants")
else:
    grants_dicts = [{
        "id": g.id,
        "name": g.name,
        "funder_name": g.funder_name,
        "url": g.url,
        "description": g.description,
        "cause": g.cause,
        "deadline": g.deadline,
        "grant_type": g.grant_type,
        "warm_lead": g.warm_lead,
    } for g in all_grants]
    
    scored_grants = score_grants(grants_dicts, org_profile)
    
    db = SessionLocal()
    for scored in scored_grants:
        grant = db.query(Grant).filter(Grant.id == scored["id"]).first()
        if grant:
            grant.fit_score = scored["fit_score"]
            grant.ai_relevance_score = scored["ai_relevance_score"]
            grant.eligibility_score = scored["eligibility_score"]
            if scored["fit_score"] < 40:
                grant.status = GrantStatus.ARCHIVED.value
    db.commit()
    db.close()
    
    tab1, tab2 = st.tabs(["⭐ All Grants", "🎯 Inbox (≥70)"])
    
    with tab1:
        col1, col2 = st.columns(2)
        col1.metric("Total", len(scored_grants))
        col2.metric("Inbox", len([g for g in scored_grants if g["fit_score"] >= 70]))
        st.divider()
        for grant in scored_grants:
            with st.expander(f"**{grant['name']}** · {grant['fit_score']}%"):
                col1, col2, col3 = st.columns(3)
                col1.metric("Match", f"{grant['fit_score']}%")
                col2.metric("Relevance", f"{grant['ai_relevance_score']}%")
                col3.metric("Eligibility", f"{grant['eligibility_score']}/30")
                if grant["warm_lead"]:
                    st.success("🤝 Warm lead")
                if grant.get("url"):
                    st.markdown(f"🔗 [{grant['funder_name']}]({grant['url']})")
                explanation = explain_match(grant, org_profile)
                st.info(explanation)
                if st.button("📝 Draft", key=f"draft_{grant['id']}"):
                    draft = generate_draft(grant, org_profile)
                    st.text_area("", value=draft, height=150, key=f"txt_{grant['id']}")
    
    with tab2:
        inbox = [g for g in scored_grants if g["fit_score"] >= 70]
        st.subheader(f"High Priority Grants ({len(inbox)})")
        if not inbox:
            st.info("No grants in inbox.")
        else:
            for grant in inbox:
                with st.expander(f"**{grant['name']}** · {grant['fit_score']}%"):
                    st.metric("Score", f"{grant['fit_score']}%")
                    if grant.get("url"):
                        st.markdown(f"🔗 [Apply]({grant['url']})")
                    st.info(explain_match(grant, org_profile))

st.divider()
st.caption("🚀 FundMatch Phase 1 MVP")