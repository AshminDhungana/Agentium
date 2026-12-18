"""Configuration for alembic tests - disable coverage since these are DB migration tests."""
import pytest

# Disable coverage for all tests in this directory
pytestmark = pytest.mark.no_cover


def pytest_configure(config):
    """Disable coverage for alembic tests."""
    if hasattr(config, '_cov_config'):
        config._cov_config.no_cover = True