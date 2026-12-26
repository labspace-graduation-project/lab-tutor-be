"""Assign a verified adult to the study, or record an outage that ended a session. Changes nothing without --apply."""
import argparse
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.repositories import study


class Refused(Exception):
    pass


def lock_account(db, uid):
    study.lock_participant(db, uid)
    if not db.scalar(text("SELECT active FROM users WHERE id = :uid"), {"uid": uid}):
        raise Refused("Active account not found")


def assign(db, uid, initial, follow_up):
    """Run inside the caller's transaction. An existing assignment is never changed."""
    lock_account(db, uid)
    if initial == follow_up:
        raise Refused("The two sessions need different tasks")
    found = db.scalar(text("""
        SELECT count(*) FROM practice_study_tasks t JOIN problems p ON p.id = t.problem_id AND NOT p.published
        WHERE t.id IN (:initial, :follow_up)
    """), {"initial": initial, "follow_up": follow_up})
    if found != 2:
        raise Refused("Both tasks must be imported and unpublished")
    if study.session(db, uid, "initial") or study.session(db, uid, "follow_up"):
        raise Refused("Already assigned")
    if any(row.withdrawn_at and row.type != "ai_training" for row in study.history(db, uid)):
        raise Refused("This participant withdrew and cannot rejoin")
    for phase, task in (("initial", initial), ("follow_up", follow_up)):
        db.execute(text("""
            INSERT INTO practice_study_sessions (user_id, phase, task_id, adult_verified_at)
            VALUES (:uid, :phase, :task, clock_timestamp())
        """), {"uid": uid, "phase": phase, "task": task})


def interrupt(db, uid, phase):
    """Run inside the caller's transaction. A pass or Finish stands. Rescheduling needs an approved rule."""
    lock_account(db, uid)
    row = study.session(db, uid, phase)
    if row is None or row.started_at is None:
        raise Refused("Session not started")
    if row.close_reason not in (None, "expired"):
        raise Refused(f"Session already closed: {row.close_reason}")
    later = study.session(db, uid, "follow_up")
    if phase == "initial" and later and later.started_at:
        raise Refused("The follow-up already started")
    db.execute(text("""
        UPDATE practice_study_sessions
        SET closed_at = coalesce(closed_at, least(clock_timestamp(), deadline_at)), close_reason = 'interrupted'
        WHERE user_id = :uid AND phase = :phase AND (close_reason IS NULL OR close_reason = 'expired')
    """), {"uid": uid, "phase": phase})
    if study.session(db, uid, phase).close_reason != "interrupted":
        raise Refused("Session already closed: passed")  # the worker saved a pass just now


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("assign", help="Create both sessions for one participant")
    add.add_argument("user_id", type=int)
    add.add_argument("initial_task", type=UUID)
    add.add_argument("follow_up_task", type=UUID)
    add.add_argument("--adult-verified", action="store_true", required=True,
                     help="Confirm that the team checked this person is an adult")
    stop = commands.add_parser("interrupt", help="Record that an outage prevented completion")
    stop.add_argument("user_id", type=int)
    stop.add_argument("phase", choices=("initial", "follow_up"))
    for command in (add, stop):
        command.add_argument("--apply", action="store_true", help="Commit the change")
    args = parser.parse_args()
    with Session(get_engine()) as db:
        try:
            if args.command == "assign":
                assign(db, args.user_id, args.initial_task, args.follow_up_task)
            else:
                interrupt(db, args.user_id, args.phase)
        except Refused as error:
            parser.error(str(error))
        if args.apply:
            db.commit()
    print("Saved" if args.apply else "Checked. Nothing changed. Repeat with --apply to save")


if __name__ == "__main__":
    main()
