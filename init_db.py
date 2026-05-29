"""Initialize FundMatch database."""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Base, OrgProfile
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///fundmatch.db")

def init_db():
    """Create all database tables."""
    engine = create_engine(DATABASE_URL, echo=True)
    Base.metadata.create_all(bind=engine)
    
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        existing_profile = session.query(OrgProfile).first()
        if not existing_profile:
            profile = OrgProfile(
                name=os.getenv("DEFAULT_ORG_NAME", "Mary's House"),
                mission=os.getenv("DEFAULT_ORG_MISSION", "Providing crisis shelter, support services and pathways to safety for women and children escaping domestic violence in NSW."),
                programs=os.getenv("DEFAULT_ORG_PROGRAMS", "Crisis shelter,Counselling,Legal aid,Housing support").split(","),
                location=os.getenv("DEFAULT_ORG_LOCATION", "NSW"),
                abn=os.getenv("DEFAULT_ORG_ABN"),
                acnc_charity_id=os.getenv("DEFAULT_ORG_ACNC_ID"),
            )
            session.add(profile)
            session.commit()
            print("✅ Database initialized with default org profile")
        else:
            print("✅ Database already initialized")
    finally:
        session.close()

if __name__ == "__main__":
    init_db()