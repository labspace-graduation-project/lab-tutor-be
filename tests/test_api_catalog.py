import pytest

from app.models.catalog import Course, Problem


@pytest.fixture
def catalog(problem_id, import_catalog):
    import_catalog()
    return problem_id


def test_catalog_is_empty_until_content_is_imported(client, db, import_catalog):
    from app.models.catalog import Topic

    course = Course(title="Late", description="d", published=True)
    db.add(course)
    db.flush()
    topic = Topic(course_id=course.id, name="Arrays")
    db.add(topic)
    db.flush()
    late = Problem(
        course_id=course.id, topic_id=topic.id, title="Late", statement="s", constraints="c",
        difficulty="easy", starter_code_c="c", starter_code_cpp="cpp", published=True,
    )
    db.add(late)
    db.commit()
    # Legacy rows alone are not public; only the v2 catalog is served.
    assert [c["title"] for c in client.get("/api/v1/courses").json()] == []
    assert client.get(f"/api/v1/problems/{late.id}").status_code == 404
    import_catalog()
    assert [c["title"] for c in client.get("/api/v1/courses").json()] == ["Late"]
    assert client.get(f"/api/v1/problems/{late.id}").status_code == 200


def test_public_catalog_needs_no_sign_in_and_lists_published_content(client, catalog):
    courses = client.get("/api/v1/courses")
    assert courses.status_code == 200 and [c["title"] for c in courses.json()] == ["DSA"]
    course_id = courses.json()[0]["id"]
    problems = client.get(f"/api/v1/courses/{course_id}/problems").json()
    assert problems == [{"id": catalog, "course_id": course_id, "title": "Sum", "topic": "Arrays", "difficulty": "easy"}]


def test_problem_detail_has_starters_and_visible_examples_but_never_hidden_data(client, catalog):
    res = client.get(f"/api/v1/problems/{catalog}")
    body = res.json()
    assert {s["language"] for s in body["starter_code"]} == {"c", "cpp"}
    assert body["visible_examples"] == [{"input": "1 2", "expected_output": "3"}]
    assert "SECRET" not in res.text and "hidden" not in res.text.lower()


def test_unpublished_course_and_problem_are_private(client, catalog, db):
    course_id = client.get("/api/v1/courses").json()[0]["id"]
    db.get(Problem, catalog).published = False
    db.commit()
    assert client.get(f"/api/v1/problems/{catalog}").status_code == 404
    assert client.get(f"/api/v1/courses/{course_id}/problems").json() == []
    db.get(Problem, catalog).published = True
    db.get(Course, course_id).published = False
    db.commit()
    assert client.get("/api/v1/courses").json() == []
    assert client.get(f"/api/v1/courses/{course_id}/problems").status_code == 404
    assert client.get(f"/api/v1/problems/{catalog}").status_code == 404


@pytest.mark.parametrize("path", [
    "/api/v1/courses?limit=0", "/api/v1/courses?limit=101", "/api/v1/courses?offset=-1",
    "/api/v1/courses?offset=10001", "/api/v1/courses/0/problems", "/api/v1/problems/0",
    "/api/v1/problems/2147483648", "/api/v1/problems/abc",
])
def test_invalid_ids_and_paging_are_rejected(client, path):
    assert client.get(path).status_code == 422


def test_unknown_course_and_problem_return_404(client, catalog):
    assert client.get("/api/v1/courses/999999/problems").status_code == 404
    assert client.get("/api/v1/problems/999999").status_code == 404
