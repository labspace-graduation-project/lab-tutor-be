"""One publication rule: a withdrawn lab is gone from the catalog, recommendations, runs, submissions and hints."""
import pytest
from sqlalchemy import text

COOKIE = "lab_tutor_session"
CODE = {"language": "cpp", "source_code": "int main() { return 0; }"}

# Each statement withdraws problem :id a different way; all must have the same effect.
WITHDRAWALS = {
    "legacy_problem": "UPDATE problems SET published = false WHERE id = :id",
    "legacy_course": "UPDATE courses SET published = false",
    "path": "UPDATE learning_paths SET published_at = NULL",
    "subject": "UPDATE subjects SET published_at = NULL",
}


@pytest.fixture
def withdraw(db):
    def run(how: str, problem_id: int) -> None:
        db.execute(text(WITHDRAWALS[how]), {"id": problem_id})
        db.commit()

    return run


def hint(client, token, problem_id):
    return client.post(f"/api/v1/problems/{problem_id}/hints", json={"level": 1}, cookies={COOKIE: token})


def run_and_submit(client, token, problem_id):
    return [
        client.post(f"/api/v1/{path}", json={"problem_id": problem_id, **CODE}, cookies={COOKIE: token})
        for path in ("runs", "submissions")
    ]


def test_published_lab_is_available_everywhere(client, problem_id, make_user):
    token = make_user("a")
    assert client.get(f"/api/v1/problems/{problem_id}").status_code == 200
    assert hint(client, token, problem_id).status_code == 200
    assert [r.status_code for r in run_and_submit(client, token, problem_id)] == [202, 202]
    recs = client.get("/api/v1/me/recommendations", cookies={COOKIE: token}).json()
    assert [r["problem_id"] for r in recs] == [problem_id]


@pytest.mark.parametrize("how", WITHDRAWALS)
def test_withdrawn_lab_is_unavailable_everywhere(client, problem_id, make_user, withdraw, how):
    token = make_user("a")
    withdraw(how, problem_id)
    assert client.get(f"/api/v1/problems/{problem_id}").status_code == 404
    listed = client.get("/api/v1/courses/1/problems")  # 404 once the whole course is withdrawn
    assert listed.status_code == 404 or problem_id not in [p["id"] for p in listed.json()]
    assert hint(client, token, problem_id).status_code == 404
    assert [r.status_code for r in run_and_submit(client, token, problem_id)] == [404, 404]
    assert client.get("/api/v1/me/recommendations", cookies={COOKIE: token}).json() == []
    progress = client.get("/api/v1/me/progress", cookies={COOKIE: token}).json()
    assert progress["total_problems"] == 0 and progress["topics"] == []


def test_withdrawing_one_lab_keeps_the_others(client, make_problem, make_user, withdraw):
    token = make_user("a")
    keep, drop = make_problem("Keep"), make_problem("Drop")
    withdraw("legacy_problem", drop)
    assert [p["id"] for p in client.get("/api/v1/courses/1/problems").json()] == [keep]
    assert client.get(f"/api/v1/problems/{keep}").status_code == 200
    assert hint(client, token, keep).status_code == 200


def test_the_five_arrays_labs_stay_visible(client, db, make_user):
    from app.seed_first_lab import seed_first_lab

    assert seed_first_lab(db) == 5
    db.commit()
    course = client.get("/api/v1/courses").json()[0]
    problems = client.get(f"/api/v1/courses/{course['id']}/problems").json()
    assert len(problems) == 5
    token = make_user("a")
    assert all(hint(client, token, p["id"]).status_code == 200 for p in problems[:1])
    recs = client.get("/api/v1/me/recommendations", cookies={COOKIE: token}).json()
    assert {r["problem_id"] for r in recs} <= {p["id"] for p in problems} and recs


def test_reseeding_adds_the_full_size_case_to_existing_labs(db):
    from app.seed_first_lab import seed_first_lab

    seed_first_lab(db)
    db.execute(text("DELETE FROM hidden_tests WHERE position = 4"))
    before = db.execute(text("SELECT id, input FROM hidden_tests ORDER BY id")).all()
    assert seed_first_lab(db) == 0
    full = db.execute(text("SELECT input FROM hidden_tests WHERE position = 4")).scalars().all()
    assert len(full) == 5 and all(case.startswith("1000\n") for case in full)
    assert db.execute(text("SELECT id, input FROM hidden_tests WHERE position < 4 ORDER BY id")).all() == before
