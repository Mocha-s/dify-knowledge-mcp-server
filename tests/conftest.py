"""
Pytest Configuration
Configures test execution, fixtures, and test environment setup
"""
import pytest
import asyncio
import os
import sys
from unittest.mock import patch

# Add project root to Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


def pytest_configure(config):
    """Configure pytest with custom markers and settings"""
    config.addinivalue_line(
        "markers", "asyncio: mark test as an asyncio coroutine"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "unit: mark test as unit test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_environment():
    """Provide clean environment for testing"""
    test_env = {
        "DIFY_API_KEY": "test-api-key-12345",
        "DIFY_API_BASE_URL": "https://test.dify.api.com/v1",
        "DIFY_TIMEOUT": "30",
        "DIFY_MAX_RETRIES": "3",
        "DIFY_RETRY_BACKOFF": "2.0"
    }
    
    with patch.dict(os.environ, test_env, clear=True):
        yield test_env


@pytest.fixture
def mock_registry_config():
    """Provide mock registry configuration"""
    return {
        "version": "2.0",
        "metadata": {
            "protocol_version": "2025-06-18",
            "registry_name": "test-dify-tools"
        },
        "services": {
            "dify_list_knowledge_bases": {
                "name": "dify_list_knowledge_bases",
                "title": "List Knowledge Bases",
                "description": "Test knowledge base listing",
                "schema": {
                    "type": "object",
                    "properties": {
                        "limit": {"type": "integer", "default": 20},
                        "offset": {"type": "integer", "default": 0},
                        "keyword": {"type": "string"},
                        "tags": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": []
                },
                "strategies": [
                    {"name": "default", "default": True},
                    {"name": "filtered", "default": False}
                ]
            }
        }
    }


# Pytest collection hooks
def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers based on test paths"""
    for item in items:
        # Add markers based on test file names
        if "test_integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)
        elif any(name in item.nodeid for name in ["test_dify_api_client", "test_services", "test_configuration"]):
            item.add_marker(pytest.mark.unit)
        
        # Mark slow tests
        if any(name in item.nodeid for name in ["test_concurrent", "test_performance", "test_timeout"]):
            item.add_marker(pytest.mark.slow)


# Custom pytest command line options
def pytest_addoption(parser):
    """Add custom command line options"""
    parser.addoption(
        "--run-integration",
        action="store_true",
        default=False,
        help="Run integration tests"
    )
    parser.addoption(
        "--skip-slow",
        action="store_true", 
        default=False,
        help="Skip slow tests"
    )


def pytest_runtest_setup(item):
    """Setup hook to skip tests based on command line options"""
    if "integration" in item.keywords and not item.config.getoption("--run-integration"):
        pytest.skip("Integration tests skipped (use --run-integration to enable)")
    
    if "slow" in item.keywords and item.config.getoption("--skip-slow"):
        pytest.skip("Slow tests skipped (use --skip-slow=false to enable)")


# Session-level fixtures
@pytest.fixture(scope="session")
def test_data_dir():
    """Provide test data directory"""
    return os.path.join(os.path.dirname(__file__), "data")


@pytest.fixture(scope="session", autouse=True)
def setup_test_environment():
    """Setup test environment before running tests"""
    # Ensure test environment is clean
    test_env_vars = [
        "DIFY_API_KEY",
        "DIFY_API_BASE_URL", 
        "DIFY_TIMEOUT",
        "DIFY_MAX_RETRIES",
        "DIFY_RETRY_BACKOFF"
    ]
    
    # Store original values
    original_values = {}
    for var in test_env_vars:
        original_values[var] = os.environ.get(var)
    
    yield
    
    # Restore original values
    for var, value in original_values.items():
        if value is not None:
            os.environ[var] = value
        elif var in os.environ:
            del os.environ[var]