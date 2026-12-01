"""Initialize the SQLite/PostgreSQL database and optionally seed synthetic demo consultations."""

import argparse
from app.database import Base, SessionLocal, engine
from app.models.clinical import Consultation
from app.api.routes_demo import create_demo_consultation


def init_db(seed_demo: bool = False):
    Base.metadata.create_all(bind=engine)
    if not seed_demo:
        print("Database tables initialized.")
        return

    db = SessionLocal()
    try:
        existing = db.query(Consultation).count()
        if existing > 0:
            print(f"Database already has {existing} consultation(s); skipping demo seed.")
            return
        for key in ("fever_cough", "diabetes_followup", "hypertension_followup", "tamil_english_uri"):
            create_demo_consultation(scenario_key=key, include_audit_challenges=True, db=db)
        print("Seeded 4 synthetic demo consultations (clearly marked is_demo=True).")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Initialize VaaniVeda database.")
    parser.add_argument("--seed-demo", action="store_true", help="Seed synthetic demo consultations.")
    args = parser.parse_args()
    init_db(seed_demo=args.seed_demo)
