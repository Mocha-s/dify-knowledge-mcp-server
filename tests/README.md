"""
Test Documentation and Usage Guide
Comprehensive guide for running and understanding the test suite
"""

# Dify Knowledge MCP Server Test Suite

This directory contains a comprehensive test suite for the Dify Knowledge Base MCP integration, providing thorough validation of functionality, integration quality, and protocol compliance.

## Test Structure

### Test Categories

#### 1. Unit Tests
- **`test_dify_api_client.py`**: Tests HTTP client functionality, authentication, retry logic, and error handling
- **`test_services.py`**: Tests individual service strategies, business logic, and service integration

#### 2. Integration Tests  
- **`test_mcp_compliance.py`**: Tests MCP 2025-06-18 protocol compliance, JSON-RPC format validation, and tool registration
- **`test_integration.py`**: Tests end-to-end MCP tool execution and complete workflows

#### 3. Error Handling Tests
- **`test_error_handling.py`**: Tests API failures, network issues, retry mechanisms, and circuit breaker behavior

#### 4. Configuration Tests
- **`test_configuration.py`**: Tests environment variable overrides, configuration validation, and security settings

## Key Testing Areas

### 1. API Client Testing (`test_dify_api_client.py`)
```python
# Tests cover:
- HTTP client initialization and session management
- Authentication header generation and validation
- Retry logic for transient failures (429, 500, 502, 503, 504)
- Exponential backoff delay calculation
- Network error handling and timeouts
- API response parsing and error mapping
- Health check functionality
- Configuration loading from environment variables
```

### 2. Service Layer Testing (`test_services.py`)
```python
# Tests cover:
- Strategy pattern implementation and registration
- Business logic execution for each service
- Input parameter validation and type checking
- Response formatting and data transformation
- Error handling at the service layer
- Service configuration loading from registry
- Async context manager patterns
```

### 3. MCP Protocol Compliance (`test_mcp_compliance.py`)
```python
# Tests cover:
- Protocol version negotiation (2025-06-18)
- JSON-RPC 2.0 request/response format validation
- ToolResult format compliance with MCP specification
- Server capability declarations
- Tool information structure validation
- Content type implementations (text, image, resource)
- Complete initialization handshake flow
```

### 4. Error Handling (`test_error_handling.py`)
```python
# Tests cover:
- Exception to error code mapping
- Sensitive information filtering in error responses
- Custom MCP exception handling
- Retry mechanisms with exponential backoff
- Circuit breaker pattern implementation
- Network timeout and recovery scenarios
- Authentication and authorization error handling
```

### 5. Configuration Management (`test_configuration.py`)
```python
# Tests cover:
- Environment variable loading and validation
- Configuration precedence (ENV > registry > defaults)
- Security configuration validation
- Service schema validation
- Registry-based configuration loading
- Environment-specific configurations (dev/prod/test)
```

### 6. Integration Testing (`test_integration.py`)
```python
# Tests cover:
- Complete tool execution workflows
- Concurrent operation handling
- Performance and timing validation
- Mixed operation types
- Error recovery mechanisms
- Timeout handling in real scenarios
```

## Running Tests

### Prerequisites
```bash
# Install test dependencies
pip install -r tests/requirements-test.txt

# Set required environment variables
export DIFY_API_KEY="test-api-key-12345"
export DIFY_API_BASE_URL="https://test.dify.api.com/v1"
```

### Test Execution Options

#### Quick Test Suite (Recommended for Development)
```bash
python tests/run_tests.py fast
```

#### Full Test Suite
```bash
python tests/run_tests.py
```

#### Unit Tests Only
```bash
python tests/run_tests.py unit
```

#### Integration Tests Only
```bash
python tests/run_tests.py integration
```

#### Critical Path Tests
```bash
python tests/run_tests.py critical
```

#### With Coverage Report
```bash
python tests/run_tests.py coverage
```

#### Specific Test Categories
```bash
python tests/run_tests.py compliance      # MCP protocol compliance
python tests/run_tests.py error-handling  # Error handling and retries
python tests/run_tests.py config          # Configuration validation
python tests/run_tests.py api-client      # API client functionality
python tests/run_tests.py services        # Service layer logic
```

### Direct Pytest Execution
```bash
# Run all tests with verbose output
pytest tests/ -v

# Run specific test file
pytest tests/test_dify_api_client.py -v

# Run specific test method
pytest tests/test_services.py::TestDifyListDefaultStrategy::test_execute_success -v

# Run with markers
pytest tests/ -m "unit" -v          # Unit tests only
pytest tests/ -m "integration" -v   # Integration tests only
pytest tests/ -m "not slow" -v      # Skip slow tests
```

## Test Configuration

### Environment Variables
```bash
# Required for API client tests
DIFY_API_KEY="test-api-key-12345"

# Optional configuration overrides
DIFY_API_BASE_URL="https://test.dify.api.com/v1"
DIFY_TIMEOUT="30"
DIFY_MAX_RETRIES="3"
DIFY_RETRY_BACKOFF="2.0"
```

### Pytest Configuration (`conftest.py`)
- Session-level fixtures for event loop and environment setup
- Automatic test marking based on file names
- Command-line options for selective test execution
- Mock fixtures for common testing scenarios

## Test Quality Standards

### Coverage Goals
- **Critical Path Coverage**: 95%+ for core business logic
- **API Integration Coverage**: 90%+ for API client functionality  
- **Error Handling Coverage**: 85%+ for error scenarios
- **Overall Coverage**: 75%+ total code coverage

### Test Types Distribution
- **Unit Tests**: 60% of test effort (fast, isolated)
- **Integration Tests**: 30% of test effort (realistic scenarios)
- **End-to-End Tests**: 10% of test effort (complete workflows)

### Performance Standards
- Unit tests should complete in < 100ms each
- Integration tests should complete in < 1 second each
- Full test suite should complete in < 30 seconds
- Critical path tests should complete in < 10 seconds

## Mocking and Test Data

### API Client Mocking
```python
# Mock HTTP responses
mock_response = AsyncMock()
mock_response.status = 200
mock_response.json = AsyncMock(return_value={"data": []})

# Mock API client methods
with patch.object(client, 'list_datasets', new_callable=AsyncMock) as mock_api:
    mock_api.return_value = {"data": [], "total": 0}
```

### Service Configuration Mocking
```python
# Mock service configuration
mock_config = {
    "schema": {
        "type": "object",
        "properties": {
            "limit": {"type": "integer", "default": 20}
        }
    }
}
```

### Environment Variable Mocking
```python
# Mock environment variables
with patch.dict(os.environ, {"DIFY_API_KEY": "test-key"}):
    config = load_dify_config()
```

## Continuous Integration

### CI Test Pipeline
```yaml
# Example CI configuration
test:
  script:
    - pip install -r tests/requirements-test.txt
    - python tests/run_tests.py coverage
    - python tests/run_tests.py integration
  coverage: '/TOTAL.*\s+(\d+%)$/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml
    paths:
      - htmlcov/
```

### Pre-commit Testing
```bash
# Run critical tests before commit
python tests/run_tests.py critical

# Run fast tests for quick validation
python tests/run_tests.py fast
```

## Debugging Tests

### Verbose Output
```bash
pytest tests/ -v -s  # -s shows print statements
```

### Debug Specific Test
```bash
pytest tests/test_dify_api_client.py::TestDifyAPIClient::test_list_datasets_success -v -s --pdb
```

### Log Configuration
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## Contributing to Tests

### Adding New Tests
1. Choose appropriate test file based on functionality
2. Follow existing naming conventions (`test_*` functions)
3. Use appropriate markers (`@pytest.mark.unit`, `@pytest.mark.asyncio`)
4. Include docstrings explaining test purpose
5. Mock external dependencies appropriately
6. Verify both success and failure scenarios

### Test Naming Conventions
```python
def test_component_action_condition(self):
    """Test [component] [action] [condition/scenario]"""
    
# Examples:
def test_api_client_retry_on_server_error(self):
def test_service_validation_missing_required_param(self):
def test_mcp_compliance_tool_result_format(self):
```

### Best Practices
- Test one thing per test function
- Use descriptive test names and docstrings
- Mock external dependencies (API calls, file I/O)
- Test both success and error scenarios
- Verify error messages and types
- Use fixtures for common setup
- Keep tests independent and deterministic

This comprehensive test suite ensures the Dify Knowledge Base MCP integration is robust, reliable, and compliant with all specifications.