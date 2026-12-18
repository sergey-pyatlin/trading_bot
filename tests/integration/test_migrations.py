import pytest
from django.core.management import call_command


@pytest.mark.django_db
def test_migrations_apply_without_pending_changes() -> None:
    call_command("migrate", interactive=False, verbosity=0)
    call_command("makemigrations", check=True, dry_run=True, verbosity=1)
