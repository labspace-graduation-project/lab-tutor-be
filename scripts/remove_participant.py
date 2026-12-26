"""Draft removal of one participant's stored data (GRA-48). Prints row counts only. Changes nothing without --apply."""
import argparse
import json
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_engine

# Every table with a foreign key to users needs a decision here. Children come before the rows they refer to.
DELETE = (
    "learner_unit_progress", "learner_skill_progress", "learner_point_awards", "learner_badges",
    "practice_skill_events", "practice_skill_status", "practice_assessment_problems", "practice_assessments",
    "practice_guided_practice", "practice_mistake_detections", "practice_lesson_completions",
    "practice_check_answers", "practice_activity_requests", "code_hint_usage", "tutoring_sessions",
    "hint_requests", "practice_attempts", "judging_attempts", "browser_sessions",
    "practice_study_sessions",  # migration 0016, PR #50
)
CONSENTS = ("practice_consent_receipts", "practice_consents")  # receipts arrive with migration 0017, PR #50
HANDLED = {*DELETE, *CONSENTS, "audit_events", "email_auth_tokens"}


class Refused(Exception):
    pass


def linked_tables(db):
    return set(db.scalars(text("""
        SELECT conrelid::regclass::text FROM pg_constraint WHERE contype = 'f' AND confrelid = 'users'::regclass
    """)))


def remove(db, uid, consents):
    """Run inside the caller's transaction. `consents` is "delete", or "retain" to move them to a blank account."""
    if consents not in ("delete", "retain"):
        raise ValueError("Choose delete or retain")
    tables = linked_tables(db)
    if unknown := tables - HANDLED:
        raise Refused(f"Decide how to handle: {', '.join(sorted(unknown))}")
    # Same order as a password reset: its link first, then the account.
    db.execute(text("SELECT 1 FROM email_auth_tokens WHERE user_id = :uid FOR UPDATE"), {"uid": uid})
    # Requests already in progress wait here. Their late writes fail because this account ID is always deleted.
    user = db.execute(text("SELECT email FROM users WHERE id = :uid FOR UPDATE"), {"uid": uid}).one_or_none()
    if user is None:
        raise Refused("Account not found")
    counts, kept = {}, None

    def run(name, sql):
        counts[name] = db.execute(text(sql), {"uid": uid, "email": user.email, "kept": kept}).rowcount

    # PostgreSQL excludes cascaded rows from the judging_attempts DELETE count.
    # Follow the same foreign keys as the cascade, including on older schemas.
    for child in ("practice_study_attempts", "practice_study_hints"):
        if db.scalar(text("SELECT to_regclass(:name)"), {"name": child}) is not None:
            counts[child] = db.scalar(text(f"""
                SELECT count(*) FROM {child} c
                JOIN judging_attempts a ON a.id = c.attempt_id WHERE a.user_id = :uid
            """), {"uid": uid})

    for table in (*DELETE, *(CONSENTS if consents == "delete" else ())):
        if table in tables:
            run(table, f"DELETE FROM {table} WHERE user_id = :uid")
    # Codes sent before sign-up carry an address and no account. Another account may share the address.
    run("email_auth_tokens", """
        DELETE FROM email_auth_tokens
        WHERE user_id = :uid OR (user_id IS NULL AND lower(email) = lower(:email))
    """)
    run("audit_events (unlinked)", "UPDATE audit_events SET actor_user_id = NULL WHERE actor_user_id = :uid")
    if consents == "retain":
        kept = db.scalar(text("""
            INSERT INTO users (google_subject, active) VALUES (:subject, false) RETURNING id
        """), {"subject": f"removed:{uuid4()}"})
        for table in CONSENTS:
            if table in tables:
                run(f"{table} (moved)", f"UPDATE {table} SET user_id = :kept WHERE user_id = :uid")
    run("users", "DELETE FROM users WHERE id = :uid")
    return counts, kept


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("user_id", type=int)
    parser.add_argument("--consents", choices=("delete", "retain"), required=True)
    parser.add_argument("--apply", action="store_true", help="Commit. This cannot be undone")
    args = parser.parse_args()
    with Session(get_engine()) as db:
        try:
            counts, kept = remove(db, args.user_id, args.consents)
        except Refused as error:
            parser.error(str(error))
        if args.apply:
            db.commit()
    # The blank account exists only once applied. Record its ID to find the retained consents.
    print(json.dumps({"applied": args.apply, "consent_account": kept if args.apply else None, "rows": counts}, indent=2))


if __name__ == "__main__":
    main()
