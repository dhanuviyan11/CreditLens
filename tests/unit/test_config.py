"""Tests for application configuration."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_settings_assembles_database_url() -> None:
    settings = Settings(
        postgres_user="u",
        postgres_password="p",
        postgres_host="db",
        postgres_port=5432,
        postgres_db="cl",
        database_url=None,
    )
    assert settings.database_url == "postgresql+psycopg://u:p@db:5432/cl"


def test_settings_rejects_default_page_size_exceeding_max() -> None:
    with pytest.raises(ValidationError):
        Settings(default_page_size=200, max_page_size=100)
