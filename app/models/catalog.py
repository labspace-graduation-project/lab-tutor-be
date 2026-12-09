from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, RecordTimestampsMixin


class Course(RecordTimestampsMixin, Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    published: Mapped[bool] = mapped_column(server_default=false())
    position: Mapped[int] = mapped_column(server_default="0")


class Topic(RecordTimestampsMixin, Base):
    __tablename__ = "topics"
    __table_args__ = (UniqueConstraint("course_id", "id", name="uq_topics_course_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    name: Mapped[str] = mapped_column(String(120))


class Problem(RecordTimestampsMixin, Base):
    __tablename__ = "problems"
    __table_args__ = (
        ForeignKeyConstraint(
            ["course_id", "topic_id"],
            ["topics.course_id", "topics.id"],
            name="fk_problems_course_topic",
        ),
        CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="ck_problems_difficulty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    topic_id: Mapped[int]
    title: Mapped[str] = mapped_column(String(200))
    statement: Mapped[str] = mapped_column(Text)
    constraints: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[str] = mapped_column(String(10))
    starter_code_c: Mapped[str] = mapped_column(Text)
    starter_code_cpp: Mapped[str] = mapped_column(Text)
    published: Mapped[bool] = mapped_column(server_default=false())
    position: Mapped[int] = mapped_column(server_default="0")


class VisibleExample(RecordTimestampsMixin, Base):
    __tablename__ = "visible_examples"
    __table_args__ = (
        UniqueConstraint("problem_id", "position", name="uq_visible_examples_problem_position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"))
    position: Mapped[int]
    input: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str] = mapped_column(Text)
