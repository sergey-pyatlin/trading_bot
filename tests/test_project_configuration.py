from pathlib import Path

import pytest
import yaml
from django.core.exceptions import ImproperlyConfigured

from config.settings.security import validate_production_secret

ROOT = Path(__file__).resolve().parents[1]


def test_compose_defines_foundation_services_and_separate_migrations() -> None:
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))

    services = compose["services"]
    assert {"web", "migrate", "celery-worker", "celery-beat", "postgres", "redis"} <= set(
        services
    )
    assert services["migrate"]["profiles"] == ["tools"]
    assert "migrate" not in services["web"]["command"]
    assert "config.asgi:application" in services["web"]["command"]


def test_ci_runs_quality_checks_and_builds_the_image() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))

    steps = workflow["jobs"]["quality"]["steps"]
    step_names = {step.get("name") for step in steps}
    assert {"Lint", "Type check", "Test", "Build container image"} <= step_names


def test_docker_build_context_excludes_local_secrets_and_environment() -> None:
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()

    assert ".env" in dockerignore
    assert ".env.*" in dockerignore
    assert ".git" in dockerignore


@pytest.mark.parametrize(
    "secret_key",
    [
        "",
        "   ",
        "unsafe-local-only-secret",
        "replace-with-a-random-local-secret",
        "change-me",
        "replace-me",
        "ci-only-secret-not-for-deployment",
    ],
)
def test_production_settings_reject_empty_and_public_placeholder_secrets(
    secret_key: str,
) -> None:
    with pytest.raises(ImproperlyConfigured):
        validate_production_secret(secret_key)


def test_production_settings_accept_a_non_placeholder_secret() -> None:
    validate_production_secret("a-random-production-secret-value-not-a-placeholder")


def test_container_base_images_are_pinned_to_digests() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8").splitlines()
    base_images = [line for line in dockerfile if line.startswith("FROM ")]
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))

    assert base_images
    assert all("@sha256:" in image for image in base_images)
    assert "@sha256:" in compose["services"]["postgres"]["image"]
    assert "@sha256:" in compose["services"]["redis"]["image"]


def test_ci_tags_the_built_application_image_with_the_commit_sha() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert "trading-bot:${{ github.sha }}" in workflow
