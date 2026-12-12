import logging
from time import sleep

from requests import Session as HTTPSession
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import get_engine
from app.integrations.judge0 import Judge0
from app.repositories import catalog, judging
from app.services.judging import Outcome, judge_cases


logger = logging.getLogger(__name__)


Work = judging.Work


def take_work() -> Work | None:
    with Session(get_engine()) as db, db.begin():
        judging.expire_attempts(db)
        return judging.claim_next(db)


def execute(judge: Judge0, work: Work) -> Outcome:
    with Session(get_engine()) as db:
        if catalog.get_problem(db, work.problem_id) is None:
            return Outcome("judging_error", [])
        cases = judging.load_cases(db, work.problem_id, work.revision_no, work.kind)
    if cases is None:
        return Outcome("judging_error", [])
    visible, hidden = cases
    if work.kind == "submission" and not hidden:
        return Outcome("judging_error", [])
    return judge_cases(judge, work.language, work.source, visible, hidden)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    with HTTPSession() as http:
        try:
            judge = Judge0(http, get_settings())
            get_engine()
        except ValueError as exc:
            raise SystemExit(str(exc)) from None

        while True:
            try:
                work = take_work()
                if work is None:
                    sleep(1)
                    continue
                result = execute(judge, work)
                with Session(get_engine()) as db, db.begin():
                    judging.finish_attempt(
                        db, work.id, result.status, result.visible_results,
                        result.hidden_total, result.hidden_passed,
                    )
            except SQLAlchemyError:
                logger.warning("Judging worker database operation failed")
                sleep(3)
            finally:
                work = None


if __name__ == "__main__":
    main()
