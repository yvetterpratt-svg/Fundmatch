"""FastAPI backend with routes and database integration."""

import os
import logging
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, and_
from sqlalchemy.orm import sessionmaker, Session
from pydantic import BaseModel
from dotenv import load_dotenv

from models import Base, OrgProfile, Grant, CrawlLog, SocialSignal, ApplicationDraft, GrantStatus
from matcher import score_grants, explain_match, generate_draft
from crawlers.grants_gov_au import GrantsGovAuCrawler
from crawlers.nsw_gov_au import NSWGovAuCrawler
from crawlers.dvnsw_org_au import DVNSWCrawler
from crawlers.lawcouncil_au import LawCouncilCrawler
from crawlers.fsc_org_au import FSCCrawler
from scheduler import start_scheduler, stop_scheduler

load_dotenv()

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///fundmatch.db")
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="FundMatch API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class OrgProfileSchema(BaseModel):
    name: str
    mission: str
    programs: List[str]
    location: str
    abn: Optional[str] = None
    acnc_charity_id: Optional[str] = None
    annual_income: Optional[float] = None
    class Config:
        from_attributes = True

class GrantSchema(BaseModel):
    id: int
    name: str
    funder_name: str
    url: str
    description: str
    cause: Optional[str]
    deadline: Optional[datetime]
    fit_score: int
    ai_relevance_score: int
    warm_lead: bool
    status: str
    class Config:
        from_attributes = True

@app.get("/")
def root():
    return {"message": "FundMatch API v0.1.0", "status": "running"}

@app.get("/api/crawl/status")
def get_crawl_status(db: Session = None):
    if db is None:
        db = SessionLocal()
    try:
        last_crawl = db.query(CrawlLog).order_by(CrawlLog.crawled_at.desc()).first()
        if not last_crawl:
            return {"status": "no_crawls", "message": "No crawls have been run yet"}
        return {
            "last_crawl": last_crawl.crawled_at.isoformat(),
            "status": last_crawl.status,
            "grants_found": last_crawl.grants_found,
            "grants_new": last_crawl.grants_new,
        }
    finally:
        db.close()

@app.post("/api/crawl/manual")
def manual_crawl(db: Session = None):
    if db is None:
        db = SessionLocal()
    try:
        sources = [
            GrantsGovAuCrawler(),
            NSWGovAuCrawler(),
            DVNSWCrawler(),
            LawCouncilCrawler(),
            FSCCrawler(),
        ]
        total_new = 0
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
                log = CrawlLog(
                    source=crawler.name,
                    status="success",
                    grants_found=len(grants),
                    grants_new=new_count,
                )
                db.add(log)
                db.commit()
                total_new += new_count
            except Exception as e:
                logger.error(f"Error crawling {crawler.name}: {e}")
        return {"status": "complete", "total_new": total_new}
    finally:
        db.close()

@app.get("/api/grants/inbox")
def get_inbox(db: Session = None):
    if db is None:
        db = SessionLocal()
    try:
        grants = db.query(Grant).filter(
            and_(
                Grant.fit_score >= 70,
                Grant.status != GrantStatus.ARCHIVED.value,
            )
        ).order_by(Grant.fit_score.desc()).all()
        return [GrantSchema.from_orm(g).__dict__ for g in grants]
    finally:
        db.close()

@app.get("/api/profile")
def get_profile(db: Session = None):
    if db is None:
        db = SessionLocal()
    try:
        profile = db.query(OrgProfile).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Org profile not found")
        return OrgProfileSchema.from_orm(profile).__dict__
    finally:
        db.close()

@app.post("/api/profile")
def update_profile(profile: OrgProfileSchema, db: Session = None):
    if db is None:
        db = SessionLocal()
    try:
        existing = db.query(OrgProfile).first()
        if existing:
            existing.name = profile.name
            existing.mission = profile.mission
            existing.programs = profile.programs
            existing.location = profile.location
            existing.updated_at = datetime.utcnow()
        else:
            existing = OrgProfile(**profile.dict())
            db.add(existing)
        db.commit()
        return {"status": "updated", "profile": OrgProfileSchema.from_orm(existing).__dict__}
    finally:
        db.close()

@app.on_event("startup")
async def startup_event():
    start_scheduler()

@app.on_event("shutdown")
async def shutdown_event():
    stop_scheduler()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)