from sqlalchemy import Integer, text
from sqlalchemy.orm import Session


# The only revision the public catalog serves, and so the only one students can attempt.
REVISION_NO = 1

PUBLISHED_COURSES = """
    FROM learning_paths AS path
    JOIN subjects AS subject ON subject.id = path.subject_id
    JOIN courses AS legacy ON legacy.id = path.id AND path.slug = 'course-' || legacy.id
    WHERE path.published_at <= now() AND subject.published_at <= now() AND legacy.published
"""

# Keep the existing DSA routes aligned with the legacy judge until it can run
# the revision shown by the catalog. Each old problem has one canonical course.
PUBLISHED_PROBLEM_SOURCE = """
    FROM learning_path_steps AS step
    JOIN learning_paths AS path ON path.id = step.path_id AND path.subject_id = step.subject_id
    JOIN subjects AS subject ON subject.id = step.subject_id
    JOIN learning_units AS unit ON unit.id = step.unit_id AND unit.subject_id = step.subject_id
    JOIN learning_unit_revisions AS revision ON revision.unit_id = unit.id
        AND revision.revision_no = unit.published_revision_no
    JOIN problems AS legacy ON legacy.id = unit.id AND legacy.course_id = path.id
        AND unit.slug = 'problem-' || legacy.id
    JOIN courses AS legacy_course ON legacy_course.id = legacy.course_id
        AND path.slug = 'course-' || legacy_course.id
    JOIN learning_unit_skills AS unit_skill ON unit_skill.unit_id = unit.id
        AND unit_skill.subject_id = unit.subject_id AND unit_skill.skill_id = legacy.topic_id
    JOIN skills AS skill ON skill.id = unit_skill.skill_id AND skill.subject_id = unit.subject_id
    WHERE unit.kind = 'coding_problem' AND revision.revision_no = 1
      AND revision.published_at <= now() AND path.published_at <= now()
      AND subject.published_at <= now() AND legacy.published AND legacy_course.published
"""

# Keep the existing DSA routes aligned with the legacy judge until it can run
# the revision shown by the catalog. Each old problem has one canonical course.
PUBLISHED_PROBLEMS = """
    SELECT unit.id, path.id AS course_id, unit.title, skill.name AS topic,
           CASE unit.difficulty WHEN 'beginner' THEN 'easy'
               WHEN 'intermediate' THEN 'medium' WHEN 'advanced' THEN 'hard' END AS difficulty
           {public_content}
""" + PUBLISHED_PROBLEM_SOURCE

# The single publication rule: the catalog, judging, hints and recommendations
# all accept exactly these problem IDs.
PUBLISHED_PROBLEM_IDS = text("SELECT unit.id AS id " + PUBLISHED_PROBLEM_SOURCE).columns(id=Integer)


def list_courses(db: Session, limit: int, offset: int):
    query = text(
        "SELECT path.id, path.title, COALESCE(path.description, '') AS description "
        + PUBLISHED_COURSES + " ORDER BY legacy.position, path.id LIMIT :limit OFFSET :offset"
    )
    return db.execute(query, {"limit": limit, "offset": offset}).mappings().all()


def published_course_exists(db: Session, course_id: int) -> bool:
    query = text("SELECT 1 " + PUBLISHED_COURSES + " AND path.id = :course_id")
    return db.scalar(query, {"course_id": course_id}) is not None


def list_problems(db: Session, course_id: int, limit: int, offset: int):
    query = text(
        PUBLISHED_PROBLEMS.format(public_content="")
        + " AND path.id = :course_id ORDER BY step.position, unit.id LIMIT :limit OFFSET :offset"
    )
    return db.execute(query, {"course_id": course_id, "limit": limit, "offset": offset}).mappings().all()


def get_problem(db: Session, problem_id: int):
    query = text(
        PUBLISHED_PROBLEMS.format(public_content="""
            , revision.public_content ->> 'statement' AS statement
            , revision.public_content ->> 'constraints' AS constraints
            , revision.public_content -> 'starter_code' AS starter_code
            , revision.public_content -> 'visible_examples' AS visible_examples
        """) + " AND unit.id = :problem_id"
    )
    return db.execute(query, {"problem_id": problem_id}).mappings().one_or_none()
