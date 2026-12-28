from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, EmailStr, Field, PositiveInt, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError


NOTICES = Path(__file__).parents[1] / "notices"
VERSION = Field(max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$")  # part of a file name


class StudyRehearsal(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    terms: str = VERSION
    privacy: str = VERSION
    research: str = VERSION
    minutes: PositiveInt = Field(le=1440)
    folder: Path | None = None  # approved texts may name contact people, so they stay outside this public repository

    @property
    def versions(self):
        return self.model_dump(include={"terms", "privacy", "research"})

    @property
    def notices(self):
        """The full text people agree to, by consent type."""
        return {kind: ((self.folder or NOTICES) / f"{kind}-{version}.md").read_text("utf-8") for kind, version in self.versions.items()}

    @model_validator(mode="after")
    def require_notice_texts(self) -> "StudyRehearsal":
        # Nobody may be asked to accept a text the page cannot show.
        try:
            complete = all(notice.strip() for notice in self.notices.values())
        except (OSError, UnicodeError):
            complete = False
        if not complete:
            raise ValueError("Every STUDY_REHEARSAL notice version needs its text in the notice folder.")
        return self


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_ignore_empty=True, extra="ignore", hide_input_in_errors=True
    )

    database_url: str | None = None
    google_client_id: str | None = None
    frontend_origin: str = "http://localhost:3000"
    session_cookie_secure: bool = True
    proxy_secret: SecretStr | None = None
    practice_loop: bool = False
    study_rehearsal: StudyRehearsal | None = None

    @property
    def local_site(self) -> bool:
        parsed = urlsplit(self.frontend_origin)
        return parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}

    @property
    def study_versions(self) -> dict:
        """Notice versions a participant must hold. Empty, so nobody qualifies, while the study is off."""
        return self.study_rehearsal.versions if self.practice_loop and self.study_rehearsal else {}

    qwen_cpp_pilot: bool = False
    embedded_worker: bool = False
    tutor_chat: bool = False
    code_help_go: bool = False
    code_help_url: AnyHttpUrl | None = None
    code_help_token: SecretStr | None = None
    code_help_selection: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    gemini_api_key: SecretStr | None = None
    gemini_model: str = Field(default="gemini-3.5-flash-lite", pattern=r"^[A-Za-z0-9._-]{1,120}$")

    @model_validator(mode="after")
    def validate_chat(self) -> "Settings":
        url = self.code_help_url
        # A model on this computer may only serve a site on this computer (model_service/local_tutor.py).
        on_modal = url and url.scheme == "https" and (url.host or "").endswith(".modal.run")
        local = url and url.scheme == "http" and url.host == "127.0.0.1" and self.local_site
        if self.code_help_go and (
            not self.practice_loop or self.tutor_chat or not self.code_help_selection
            or not (on_modal or local)
            or not self.code_help_token or not self.code_help_token.get_secret_value().strip()
        ):
            raise ValueError("Code help requires practice, a pinned Modal or local model and discussion disabled")
        if self.tutor_chat and not (self.gemini_api_key and self.gemini_api_key.get_secret_value().strip()):
            raise ValueError("TUTOR_CHAT requires GEMINI_API_KEY")
        return self

    smtp_host: str | None = None
    smtp_port: int = Field(default=465, ge=1, le=65535)
    smtp_security: Literal["ssl", "starttls"] = "ssl"
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: EmailStr | None = None
    judge0_base_url: AnyHttpUrl | None = None
    judge0_demo_only: bool = False
    judge0_team_emails: str = Field(default="", repr=False)
    judge0_api_key: SecretStr | None = None
    judge0_auth_mode: Literal["judge0", "rapidapi"] = "judge0"
    judge0_c_language_id: PositiveInt | None = None
    judge0_cpp_language_id: PositiveInt | None = None

    @model_validator(mode="after")
    def validate_mail_settings(self) -> "Settings":
        if bool(self.smtp_host) != bool(self.smtp_from):
            raise ValueError("Configure both SMTP_HOST and SMTP_FROM for email delivery.")
        if bool(self.smtp_username) != bool(self.smtp_password):
            raise ValueError("Configure both SMTP_USERNAME and SMTP_PASSWORD for authenticated SMTP.")
        return self

    @model_validator(mode="after")
    def validate_judge_settings(self) -> "Settings":
        url = self.judge0_base_url
        if url is not None:
            # A judge on this computer may only serve a site on this computer (scripts/local_judge.sh).
            local = url.scheme == "http" and url.host == "127.0.0.1" and self.local_site
            if not (url.scheme == "https" or local) or any((url.username, url.password, url.query, url.fragment)):
                raise ValueError("JUDGE0_BASE_URL must use HTTPS and contain no credentials, query or fragment.")
            if self.judge0_auth_mode == "rapidapi" and self.judge0_api_key is None:
                raise ValueError("JUDGE0_API_KEY is required with RapidAPI authentication.")
        return self

    @property
    def public_judge0(self) -> bool:
        url = self.judge0_base_url
        return bool(url and url.host and url.host.rstrip(".").lower() == "ce.judge0.com")

    def may_judge(self, email: str | None) -> bool:
        # Public CE on hosted staging takes provisioned synthetic accounts (.invalid cannot
        # receive registration email) and the verified emails the owner lists.
        if self.judge0_demo_only or (
            self.embedded_worker and self.public_judge0
        ):
            email = (email or "").lower()
            team = {entry.strip().lower() for entry in self.judge0_team_emails.split(",") if entry.strip()}
            return email.endswith("@lab-tutor.invalid") or email in team
        return True

    def judge_language_ids(self) -> dict[str, int]:
        if (
            self.judge0_base_url is None
            or self.judge0_c_language_id is None
            or self.judge0_cpp_language_id is None
            or self.judge0_c_language_id == self.judge0_cpp_language_id
        ):
            raise ValueError("Configure the Judge0 URL and distinct C and C++ language IDs.")
        return {"c": self.judge0_c_language_id, "cpp": self.judge0_cpp_language_id}

    @model_validator(mode="after")
    def validate_browser_settings(self) -> "Settings":
        parsed = urlsplit(self.frontend_origin)
        local_http = self.local_site
        if (
            not parsed.hostname
            or parsed.username is not None
            or self.frontend_origin != f"{parsed.scheme}://{parsed.netloc}"
            or (parsed.scheme != "https" and not local_http)
        ):
            raise ValueError("FRONTEND_ORIGIN must be an HTTPS origin or a local HTTP origin.")
        if not self.session_cookie_secure and not local_http:
            raise ValueError("An insecure session cookie is allowed only for a local HTTP origin.")
        if self.qwen_cpp_pilot and not local_http:
            raise ValueError("The Qwen C++ pilot requires a loopback HTTP frontend origin.")
        return self

    def postgres_url(self) -> URL:
        if self.database_url is None:
            raise ValueError("Set DATABASE_URL to run database operations.")
        try:
            url = make_url(self.database_url)
        except ArgumentError:
            raise ValueError("DATABASE_URL is invalid.") from None
        if url.drivername != "postgresql+psycopg":
            raise ValueError("DATABASE_URL must use the postgresql+psycopg scheme.")
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
