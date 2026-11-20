"""CLI utility to create or update an administrative HR user.

Usable locally, via Render Shell, or against remote databases (Neon, etc.).
Reads credentials from CLI arguments, environment variables, or secure interactive prompts.
Contains no hardcoded passwords.
"""

import argparse
import getpass
import os
import re
import sys

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.orm import Session
from app.database import SessionLocal, init_db
from app.models import User
from app.security import hash_password


def is_valid_email(email: str) -> bool:
    """Validate email format with a standard regex."""
    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    return bool(re.match(pattern, email.strip()))


def parse_args():
    parser = argparse.ArgumentParser(description="Create or update an HR / Admin account")
    parser.add_argument(
        "--email",
        type=str,
        default=os.getenv("ADMIN_EMAIL") or os.getenv("HR_EMAIL") or "",
        help="Account email address (or ADMIN_EMAIL/HR_EMAIL env var)",
    )
    parser.add_argument(
        "--password",
        type=str,
        default=os.getenv("ADMIN_PASSWORD") or os.getenv("HR_PASSWORD") or "",
        help="Account password (min 10 chars, or ADMIN_PASSWORD/HR_PASSWORD env var)",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    email = (args.email or "").strip()
    password = (args.password or "").strip()

    print("=" * 60)
    print(" Techwave CV Screener — Administrator Account Setup")
    print("=" * 60)

    # 1. Prompt for email if missing or invalid
    while not email or not is_valid_email(email):
        if email and not is_valid_email(email):
            print("Invalid email format. Please try again.")
        try:
            email = input("Enter admin email address: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nOperation cancelled.")
            sys.exit(1)

    # 2. Prompt for password if missing or < 10 characters
    while not password or len(password) < 10:
        if password and len(password) < 10:
            print("Password must be at least 10 characters long.")
        try:
            password = getpass.getpass("Enter password (minimum 10 characters): ").strip()
            if not password:
                continue
            if len(password) >= 10:
                confirm = getpass.getpass("Confirm password: ").strip()
                if confirm != password:
                    print("Passwords do not match. Please try again.")
                    password = ""
                    continue
        except (KeyboardInterrupt, EOFError):
            print("\nOperation cancelled.")
            sys.exit(1)

    # 3. Initialize database tables
    print("[*] Initializing database connection...")
    init_db()

    # 4. Create or update user
    db: Session = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user:
            user.password_hash = hash_password(password)
            db.commit()
            print(f"[+] Password successfully updated for existing user: {email} (ID: {user.id})")
        else:
            new_user = User(email=email, password_hash=hash_password(password))
            db.add(new_user)
            db.commit()
            db.refresh(new_user)
            print(f"[+] Successfully created admin user: {email} (ID: {new_user.id})")
        print("Setup complete. You can now log into the application.")
    except Exception as e:
        db.rollback()
        print(f"[-] Database error creating user: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
