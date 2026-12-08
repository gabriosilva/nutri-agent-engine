"""
Pytest configuration and shared fixtures for the nutri-agent-engine application.
"""
import pytest
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import AsyncMock, MagicMock, Mock
import pytz
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_db_session():
    """Mock database session for testing."""
    session = AsyncMock(spec=AsyncSession)
    return session


@pytest.fixture
def mock_settings():
    """Mock settings for testing without environment dependencies."""
    settings = Mock()
    settings.DEFAULT_TIMEZONE = "UTC"
    settings.DATABASE_URL = "sqlite:///:memory:"
    return settings


@pytest.fixture
def sample_utc_datetime():
    """A fixed UTC datetime for consistent testing."""
    return datetime(2023, 6, 15, 14, 30, 0, tzinfo=ZoneInfo("UTC"))


@pytest.fixture
def sample_timezones():
    """Common timezones used in testing."""
    return {
        "UTC": "UTC",
        "NEW_YORK": "America/New_York",
        "TOKYO": "Asia/Tokyo",
        "LONDON": "Europe/London",
        "LOS_ANGELES": "America/Los_Angeles",
        "SYDNEY": "Australia/Sydney",
        "BERLIN": "Europe/Berlin",
        "AUCKLAND": "Pacific/Auckland"
    }


@pytest.fixture
def dst_test_dates():
    """Dates around DST transitions for testing edge cases."""
    return {
        "spring_forward_ny": datetime(2023, 3, 12, 2, 0, 0),  # Spring forward in NY
        "fall_back_ny": datetime(2023, 11, 5, 1, 0, 0),       # Fall back in NY
        "spring_forward_london": datetime(2023, 3, 26, 1, 0, 0), # Spring forward in London
        "fall_back_london": datetime(2023, 10, 29, 2, 0, 0),     # Fall back in London
    }


@pytest.fixture
def sample_utc_times():
    """Common UTC timestamps for testing."""
    return {
        "morning": datetime(2024, 6, 15, 11, 0, 0, tzinfo=pytz.UTC),  # 8 AM São Paulo
        "lunch": datetime(2024, 6, 15, 16, 30, 0, tzinfo=pytz.UTC),   # 1:30 PM São Paulo
        "dinner": datetime(2024, 6, 15, 22, 0, 0, tzinfo=pytz.UTC),   # 7 PM São Paulo
    }


@pytest.fixture
def sample_sao_paulo_times():
    """Common São Paulo local times for testing."""
    sao_paulo_tz = pytz.timezone("America/Sao_Paulo")
    return {
        "morning": sao_paulo_tz.localize(datetime(2024, 6, 15, 8, 0, 0)),
        "lunch": sao_paulo_tz.localize(datetime(2024, 6, 15, 13, 30, 0)),
        "dinner": sao_paulo_tz.localize(datetime(2024, 6, 15, 19, 0, 0)),
    }


@pytest.fixture
def mock_meal_model():
    """Create a mock meal model for testing."""
    def _create_meal(meal_id=1, name="Test Meal", consumed_at=None):
        meal = MagicMock()
        meal.id = meal_id
        meal.name = name
        meal.consumed_at = consumed_at or datetime(2024, 6, 15, 16, 0, 0, tzinfo=pytz.UTC)
        meal.meal_items = []
        return meal
    return _create_meal


class MockTimezoneSettings:
    """Mock settings for testing different timezone configurations."""
    def __init__(self, default_timezone="America/Sao_Paulo"):
        self.DEFAULT_TIMEZONE = default_timezone


@pytest.fixture
def timezone_test_cases():
    """Common timezone test cases for consistent testing."""
    return [
        {
            "name": "sao_paulo",
            "timezone": "America/Sao_Paulo",
            "utc_offset_hours": -3,  # Standard time (BRT)
            "test_date": datetime(2024, 6, 15)  # Winter in Brazil
        },
        {
            "name": "new_york", 
            "timezone": "America/New_York",
            "utc_offset_hours": -4,  # EDT (summer)
            "test_date": datetime(2024, 6, 15)
        },
        {
            "name": "london",
            "timezone": "Europe/London", 
            "utc_offset_hours": 1,   # BST (summer)
            "test_date": datetime(2024, 6, 15)
        }
    ]


pytest.mark.timezone = pytest.mark.timezone
pytest.mark.integration = pytest.mark.integration
pytest.mark.unit = pytest.mark.unit


pytest_plugins = []


def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "timezone: mark test as timezone-related"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )


def pytest_collection_modifyitems(config, items):
    """Automatically mark timezone tests."""
    for item in items:
        if "timezone" in item.nodeid.lower():
            item.add_marker(pytest.mark.timezone)
        if "integration" in item.nodeid.lower():
            item.add_marker(pytest.mark.integration)