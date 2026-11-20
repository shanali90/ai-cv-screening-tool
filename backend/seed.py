"""Seed an initial admin user into the database.

Usage:
    python seed.py --email admin@example.com --password secretpass
"""

import argparse
import sys

from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.models import User
from app.security import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed an admin user")
    parser.add_argument("--email", required=True, help="User email address")
    parser.add_argument("--password", required=True, help="User password (min 8 chars)")
    args = parser.parse_args()

    # Ensure tables exist
    init_db()

    db: Session = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == args.email).first()
        if existing is not None:
            print(f"User with email '{args.email}' already exists (id={existing.id}).")
            sys.exit(0)

        user = User(
            email=args.email,
            password_hash=hash_password(args.password),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        print(f"Created user '{user.email}' with id={user.id}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
