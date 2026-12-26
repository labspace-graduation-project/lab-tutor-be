import logging
from dataclasses import dataclass
from threading import Event
from time import sleep
from uuid import UUID

from requests import Session as HTTPSession
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import get_engine
from app.integrations.judge0 import Judge0, JudgeResult, JudgeUnavailable
from app.models.auth import User
from app.repositories import catalog, judging, study
from app.services.judging import Outcome, judge_cases


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Work:
    id: UUID
    problem_id: int
    kind: str
    language: str
    source: str


def take_work() -> Work | None:
    with Session(get_engine()) as db, db.begin():
        judging.expire_attempts(db)
        attempt = judging.claim_next(db)
        if attempt is None:
            return None
        owner = db.get(User, attempt.user_id)
        if (attempt.source_code is None or owner is None or not owner.active
                or not get_settings().may_judge(owner.email)
                or not study.may_judge(db, attempt.id, get_settings().study_versions)):
            attempt.source_code = None
            attempt.status = "judging_error"
            if get_settings().embedded_worker:
                wake.set()
            return None
        work = Work(attempt.id, attempt.problem_id, attempt.kind, attempt.language, attempt.source_code)
        attempt.source_code = None
        return work


class ConsentJudge:
    """Recheck consent before each case leaves for the judge. No transaction stays open during the call."""

    def __init__(self, judge: Judge0, attempt_id: UUID):
        self.judge = judge
        self.attempt_id = attempt_id

    def run_case(self, *args, **kwargs) -> JudgeResult:
        with Session(get_engine()) as db, db.begin():
            settings = get_settings()
            # The worker may have a different endpoint from the API that admitted this attempt.
            public = settings.public_judge0 or getattr(self.judge, "public_judge0", False) is True
            allowed = study.may_judge(db, self.attempt_id, settings.study_versions, public_judge=public)
        if not allowed:
            raise JudgeUnavailable
        return self.judge.run_case(*args, **kwargs)


def execute(judge: Judge0, work: Work) -> Outcome:
    with Session(get_engine()) as db:
        if (catalog.get_problem(db, work.problem_id) is None
                and not study.is_private_task(db, work.id, work.problem_id)):
            return Outcome("judging_error", [])
        visible = [tuple(row) for row in judging.load_visible_cases(db, work.problem_id)]
        hidden = []
        patterns = {}
        if work.kind == "submission":
            hidden, patterns = judging.marked_cases(db, work.problem_id, get_settings().practice_loop)
            if not hidden:
                return Outcome("judging_error", [])
    return judge_cases(ConsentJudge(judge, work.id), work.language, work.source, visible, hidden, patterns=patterns)


def save_result(db: Session, work: Work, result: Outcome) -> None:
    # Consent may have changed while the judge was running.
    if study.may_judge(db, work.id, get_settings().study_versions):
        judging.finish_attempt(
            db, work.id, result.status, result.visible_results,
            result.hidden_total, result.hidden_passed, result.diagnoses,
        )
        study.close_if_passed(db, work.id)


wake = Event()


def main(stop: Event | None = None) -> None:
    logging.basicConfig(level=logging.INFO)
    with HTTPSession() as http:
        try:
            judge = Judge0(http, get_settings())
            get_engine()
        except ValueError as exc:
            raise SystemExit(str(exc)) from None

        while stop is None or not stop.is_set():
            if stop is not None:
                wake.wait()
                if stop.is_set():
                    return
                wake.clear()
            work = None
            try:
                work = take_work()
                if work is None:
                    if stop is None:
                        sleep(1)
                    continue
                result = execute(judge, work)
                with Session(get_engine()) as db, db.begin():
                    save_result(db, work, result)
            except SQLAlchemyError:
                logger.warning("Judging worker database operation failed")
                sleep(3)
                if stop is not None:
                    wake.set()
            finally:
                # Drain the queue before sleeping. A concurrent enqueue also sets wake.
                if stop is not None and work is not None:
                    wake.set()
                work = None


if __name__ == "__main__":
    main()
