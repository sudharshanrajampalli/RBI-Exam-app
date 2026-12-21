"""Create the owner account:  python -m app.create_admin <username>
Prompts for the password so it never lands in shell history."""
import getpass
import sys

from .db import Base, SessionLocal, engine
from .models import User
from .security import USERNAME_RE, check_password_policy, hash_password


def main() -> None:
    if len(sys.argv) != 2 or not USERNAME_RE.match(sys.argv[1]):
        sys.exit("Usage: python -m app.create_admin <username>")
    username = sys.argv[1]
    Base.metadata.create_all(engine)
    db = SessionLocal()
    user = db.query(User).filter(User.username.ilike(username)).first()
    if user:
        user.role = "admin"
        db.commit()
        print(f"{username} is now an admin.")
        return
    pw = getpass.getpass("Password: ")
    check_password_policy(pw, username)
    if pw != getpass.getpass("Repeat password: "):
        sys.exit("Passwords don't match.")
    db.add(User(username=username, password_hash=hash_password(pw), role="admin"))
    db.commit()
    print(f"Admin {username} created.")


if __name__ == "__main__":
    main()
