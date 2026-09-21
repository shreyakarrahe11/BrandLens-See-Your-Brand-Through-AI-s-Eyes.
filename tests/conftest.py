"""Offline fixtures use reserved public-looking URLs and injected bytes only."""
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))
from fixture_client import FixtureClient
FIXTURES_DIR = Path(__file__).parent / "fixtures"

@pytest.fixture
def good_site_url():
    return "https://fixture.test/index.html"

@pytest.fixture
def hidden_site_url():
    return "https://fixture.test/index.html"

@pytest.fixture
def weak_site_url():
    return "https://fixture.test/index.html"

@pytest.fixture
def good_site_client():
    return FixtureClient.from_directory(FIXTURES_DIR / "site_good")

@pytest.fixture
def hidden_site_client():
    return FixtureClient.from_directory(FIXTURES_DIR / "site_hidden")

@pytest.fixture
def weak_site_client():
    return FixtureClient.from_directory(FIXTURES_DIR / "site_weak")
