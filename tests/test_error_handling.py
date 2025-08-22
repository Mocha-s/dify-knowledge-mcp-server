"""
Error Handling and Circuit Breaker Tests
Tests API failure scenarios, network issues, retry mechanisms, and circuit breaker behavior
"""
import pytest
import asyncio
import time
from unittest.mock import AsyncMock, Mock, patch, MagicMock
from typing import Dict, Any
import aiohttp

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.client.dify_api_client import (
    DifyAPIClient,
    DifyConfig,
    DifyAPIError,
    DifyAuthenticationError,
    DifyRateLimitError,
    RetryPolicy
)
from src.protocol.error_handling import (
    MCPErrorHandler,
    MCPErrorCode,
    MCPException,
    ConfigurationError,
    AuthenticationError,
    RateLimitError,
    ToolExecutionError,
    mcp_error_handler
)
from src.services.dify_knowledge.list_knowledge_bases import DifyListKnowledgeBasesService


class TestErrorHandling:
    """Test error handling mechanisms"""
    
    @pytest.fixture
    def error_handler(self):
        """Create error handler"""
        return MCPErrorHandler()
    
    def test_create_error_response(self, error_handler):
        """Test error response creation"""
        request_id = "test-req-123"
        error_code = MCPErrorCode.INVALID_PARAMS
        message = "Parameter validation failed"
        details = {"parameter": "limit", "value": "invalid"}
        
        response = error_handler.create_error_response(
            request_id, error_code, message, details
        )
        
        # Verify JSON-RPC structure
        assert response["jsonrpc"] == "2.0"
        assert response["id"] == request_id
        assert "error" in response
        
        # Verify error structure
        error = response["error"]
        assert error["code"] == error_code.value
        assert error["message"] == message
        assert "data" in error
        assert error["data"]["request_id"] == request_id
        assert error["data"]["parameter"] == "invalid"
    
    def test_handle_exception_mapping(self, error_handler):
        """Test exception to error code mapping"""
        test_cases = [
            (ValueError("Invalid value"), MCPErrorCode.INVALID_PARAMS),
            (KeyError("Missing key"), MCPErrorCode.INVALID_PARAMS),
            (TypeError("Wrong type"), MCPErrorCode.INVALID_PARAMS),
            (FileNotFoundError("File not found"), MCPErrorCode.RESOURCE_NOT_FOUND),
            (PermissionError("Access denied"), MCPErrorCode.AUTHORIZATION_ERROR),
            (TimeoutError("Request timeout"), MCPErrorCode.TIMEOUT_ERROR),
            (ConnectionError("Connection failed"), MCPErrorCode.SERVICE_UNAVAILABLE),
            (Exception("Unknown error"), MCPErrorCode.INTERNAL_ERROR)
        ]
        
        for exception, expected_code in test_cases:
            response = error_handler.handle_exception("test-req", exception)
            
            assert response["error"]["code"] == expected_code.value
            assert isinstance(response["error"]["message"], str)
    
    def test_handle_exception_sensitive_mode(self, error_handler):
        """Test exception handling in sensitive mode"""
        exception = ValueError("Sensitive internal details")
        
        # Sensitive mode (default)
        response_sensitive = error_handler.handle_exception(
            "test-req", exception, sensitive_mode=True
        )
        
        # Should hide exception details
        assert "Sensitive internal details" not in response_sensitive["error"]["message"]
        assert response_sensitive["error"]["message"] == "参数验证失败"
        
        # Non-sensitive mode
        response_verbose = error_handler.handle_exception(
            "test-req", exception, sensitive_mode=False
        )
        
        # Should include exception details
        assert "Sensitive internal details" in response_verbose["error"]["message"]
    
    def test_mcp_exception_handling(self, error_handler):
        """Test handling of custom MCP exceptions"""
        custom_exception = ToolExecutionError(
            "Tool failed to execute",
            tool_name="test_tool",
            details={"step": "validation"}
        )
        
        response = error_handler.handle_exception("test-req", custom_exception)
        
        assert response["error"]["code"] == MCPErrorCode.TOOL_EXECUTION_ERROR.value
        assert "Tool failed to execute" in response["error"]["message"]
        assert response["error"]["data"]["tool_name"] == "test_tool"
        assert response["error"]["data"]["step"] == "validation"


class TestCustomExceptions:
    """Test custom exception classes"""
    
    def test_mcp_exception_base(self):
        """Test base MCP exception"""
        exception = MCPException(
            "Test error",
            MCPErrorCode.CONFIGURATION_ERROR,
            {"config_key": "api_key"}
        )
        
        assert str(exception) == "Test error"
        assert exception.error_code == MCPErrorCode.CONFIGURATION_ERROR
        assert exception.details["config_key"] == "api_key"
    
    def test_configuration_error(self):
        """Test configuration error"""
        exception = ConfigurationError("Missing configuration", {"key": "value"})
        
        assert exception.error_code == MCPErrorCode.CONFIGURATION_ERROR
        assert exception.details["key"] == "value"
    
    def test_authentication_error(self):
        """Test authentication error"""
        exception = AuthenticationError("Invalid credentials")
        
        assert exception.error_code == MCPErrorCode.AUTHENTICATION_ERROR
        assert "Invalid credentials" in str(exception)
    
    def test_rate_limit_error(self):
        """Test rate limit error"""
        exception = RateLimitError("Rate limit exceeded", {"retry_after": 60})
        
        assert exception.error_code == MCPErrorCode.RATE_LIMIT_ERROR
        assert exception.details["retry_after"] == 60
    
    def test_tool_execution_error(self):
        """Test tool execution error"""
        exception = ToolExecutionError(
            "Execution failed",
            "test_tool",
            {"error_type": "validation"}
        )
        
        assert exception.error_code == MCPErrorCode.TOOL_EXECUTION_ERROR
        assert exception.details["tool_name"] == "test_tool"
        assert exception.details["error_type"] == "validation"


class TestRetryMechanisms:
    """Test retry logic and backoff strategies"""
    
    @pytest.fixture
    def config(self):
        """Create test configuration with retry settings"""
        return DifyConfig(
            api_base_url="https://test.api.com",
            api_key="test-key",
            max_retries=3,
            retry_backoff_factor=2.0,
            retry_on_status=[429, 500, 502, 503, 504]
        )
    
    @pytest.fixture
    def client(self, config):
        """Create API client for testing"""
        return DifyAPIClient(config)
    
    @pytest.mark.asyncio
    async def test_retry_on_http_errors(self, client):
        """Test retry behavior on HTTP errors"""
        # Mock session with failing then succeeding responses
        mock_responses = [
            # First two attempts fail
            Mock(status=500, json=AsyncMock(return_value={"error": "Internal error"})),
            Mock(status=503, json=AsyncMock(return_value={"error": "Service unavailable"})),
            # Third attempt succeeds
            Mock(status=200, json=AsyncMock(return_value={"status": "success"}))
        ]
        
        mock_session = AsyncMock()
        mock_session.request.return_value.__aenter__.side_effect = mock_responses
        client.session = mock_session
        
        # Mock sleep to speed up test
        with patch('asyncio.sleep', new_callable=AsyncMock):
            result = await client._make_request("GET", "/test")
        
        assert result == {"status": "success"}
        assert mock_session.request.call_count == 3
    
    @pytest.mark.asyncio
    async def test_retry_on_network_errors(self, client):
        """Test retry behavior on network errors"""
        mock_session = AsyncMock()
        
        # First attempt raises network error, second succeeds
        mock_session.request.side_effect = [
            aiohttp.ClientError("Network error"),
            AsyncMock().__aenter__.return_value = Mock(
                status=200,
                json=AsyncMock(return_value={"success": True})
            )
        ]
        client.session = mock_session
        
        with patch('asyncio.sleep', new_callable=AsyncMock):
            # Network errors should be retried but will eventually fail
            with pytest.raises(DifyAPIError, match="网络请求失败"):
                await client._make_request("GET", "/test")
    
    @pytest.mark.asyncio
    async def test_no_retry_on_client_errors(self, client):
        """Test no retry on 4xx client errors"""
        mock_response = Mock(
            status=400,
            json=AsyncMock(return_value={"error": "Bad request"})
        )
        
        mock_session = AsyncMock()
        mock_session.request.return_value.__aenter__.return_value = mock_response
        client.session = mock_session
        
        with pytest.raises(DifyAPIError):
            await client._make_request("GET", "/test")
        
        # Should not retry 4xx errors
        assert mock_session.request.call_count == 1
    
    @pytest.mark.asyncio
    async def test_max_retries_exhausted(self, client):
        """Test behavior when max retries are exhausted"""
        # All attempts fail with retryable error
        mock_response = Mock(
            status=500,
            json=AsyncMock(return_value={"error": "Server error"})
        )
        
        mock_session = AsyncMock()
        mock_session.request.return_value.__aenter__.return_value = mock_response
        client.session = mock_session
        
        with patch('asyncio.sleep', new_callable=AsyncMock):
            with pytest.raises(DifyAPIError):
                await client._make_request("GET", "/test")
        
        # Should attempt max_retries + 1 times (initial + retries)
        assert mock_session.request.call_count == client.config.max_retries + 1
    
    def test_exponential_backoff_calculation(self):
        """Test exponential backoff delay calculation"""
        retry_policy = RetryPolicy(
            max_retries=5,
            backoff_factor=2.0,
            retry_on_status=[500]
        )
        
        expected_delays = [1.0, 2.0, 4.0, 8.0, 16.0]
        
        for attempt, expected_delay in enumerate(expected_delays):
            delay = retry_policy.get_backoff_delay(attempt)
            assert delay == expected_delay
        
        # Test maximum delay cap
        assert retry_policy.get_backoff_delay(10) == 60.0


class TestCircuitBreakerPatterns:
    """Test circuit breaker behavior (conceptual implementation)"""
    
    class MockCircuitBreaker:
        """Mock circuit breaker for testing"""
        
        def __init__(self, failure_threshold=5, reset_timeout=60):
            self.failure_threshold = failure_threshold
            self.reset_timeout = reset_timeout
            self.failure_count = 0
            self.last_failure_time = None
            self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
        
        def record_success(self):
            """Record successful operation"""
            self.failure_count = 0
            self.state = "CLOSED"
        
        def record_failure(self):
            """Record failed operation"""
            self.failure_count += 1
            self.last_failure_time = time.time()
            
            if self.failure_count >= self.failure_threshold:
                self.state = "OPEN"
        
        def can_execute(self):
            """Check if operation can be executed"""
            if self.state == "CLOSED":
                return True
            
            if self.state == "OPEN":
                if (time.time() - self.last_failure_time) > self.reset_timeout:
                    self.state = "HALF_OPEN"
                    return True
                return False
            
            # HALF_OPEN state
            return True
    
    def test_circuit_breaker_closed_state(self):
        """Test circuit breaker in closed state"""
        breaker = self.MockCircuitBreaker(failure_threshold=3)
        
        # Initially closed, should allow execution
        assert breaker.can_execute() == True
        assert breaker.state == "CLOSED"
        
        # Record some failures (below threshold)
        breaker.record_failure()
        breaker.record_failure()
        assert breaker.can_execute() == True
        assert breaker.state == "CLOSED"
    
    def test_circuit_breaker_open_state(self):
        """Test circuit breaker opening on failures"""
        breaker = self.MockCircuitBreaker(failure_threshold=3)
        
        # Record failures to reach threshold
        for _ in range(3):
            breaker.record_failure()
        
        # Should now be open and block execution
        assert breaker.state == "OPEN"
        assert breaker.can_execute() == False
    
    def test_circuit_breaker_half_open_state(self):
        """Test circuit breaker half-open state"""
        breaker = self.MockCircuitBreaker(failure_threshold=3, reset_timeout=1)
        
        # Trip the breaker
        for _ in range(3):
            breaker.record_failure()
        assert breaker.state == "OPEN"
        
        # Wait for reset timeout
        time.sleep(1.1)
        
        # Should transition to half-open
        assert breaker.can_execute() == True
        
        # Success should close the breaker
        breaker.record_success()
        assert breaker.state == "CLOSED"
    
    @pytest.mark.asyncio
    async def test_service_with_circuit_breaker_pattern(self):
        """Test service integration with circuit breaker pattern"""
        breaker = self.MockCircuitBreaker(failure_threshold=2)
        
        # Mock service with circuit breaker
        mock_config = {"schema": {"type": "object", "properties": {}}}
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            from src.client.dify_api_client import DifyConfig
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key"
            )
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            # Simulate repeated failures
            with patch.object(service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_api:
                mock_api.side_effect = DifyAPIError("Service error", 500)
                
                # First two calls should fail and be recorded
                for i in range(2):
                    if breaker.can_execute():
                        try:
                            await service.execute_tool({"limit": 10})
                        except:
                            pass
                        breaker.record_failure()
                
                # Circuit breaker should now be open
                assert breaker.state == "OPEN"
                assert breaker.can_execute() == False


class TestErrorRecovery:
    """Test error recovery mechanisms"""
    
    @pytest.mark.asyncio
    async def test_graceful_degradation(self):
        """Test graceful degradation on partial failures"""
        mock_config = {"schema": {"type": "object", "properties": {}}}
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            from src.client.dify_api_client import DifyConfig
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key"
            )
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            # Mock API client that fails initially then succeeds
            with patch.object(service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_api:
                # First call fails
                mock_api.side_effect = [
                    DifyAPIError("Temporary failure", 503),
                    {"data": [], "total": 0}  # Second call succeeds
                ]
                
                # First execution should fail gracefully
                result1 = await service.execute_tool({"limit": 10})
                assert result1.isError == True
                
                # Reset the mock for second call
                mock_api.side_effect = None
                mock_api.return_value = {"data": [], "total": 0}
                
                # Second execution should succeed
                result2 = await service.execute_tool({"limit": 10})
                assert result2.isError == False
    
    @pytest.mark.asyncio
    async def test_timeout_recovery(self):
        """Test recovery from timeout errors"""
        config = DifyConfig(
            api_base_url="https://test.api.com",
            api_key="test-key",
            timeout_seconds=1  # Very short timeout
        )
        
        client = DifyAPIClient(config)
        
        # Mock slow response that times out
        async def slow_response(*args, **kwargs):
            await asyncio.sleep(2)  # Longer than timeout
            return Mock(status=200, json=AsyncMock(return_value={"success": True}))
        
        mock_session = AsyncMock()
        mock_session.request.side_effect = asyncio.TimeoutError()
        client.session = mock_session
        
        # Should handle timeout gracefully
        with pytest.raises(DifyAPIError, match="网络请求失败"):
            await client._make_request("GET", "/test")
    
    @pytest.mark.asyncio
    async def test_authentication_error_recovery(self):
        """Test recovery from authentication errors"""
        mock_config = {"schema": {"type": "object", "properties": {}}}
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            from src.client.dify_api_client import DifyConfig
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="invalid-key"
            )
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            # Mock authentication error
            with patch.object(service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_api:
                mock_api.side_effect = DifyAuthenticationError("Invalid API key")
                
                result = await service.execute_tool({"limit": 10})
                
                # Should return error result with clear message
                assert result.isError == True
                assert "API认证失败" in result.content[0].text or "获取知识库列表失败" in result.content[0].text


class TestErrorDecorator:
    """Test error handling decorator"""
    
    def test_error_decorator_success(self):
        """Test decorator with successful function"""
        error_handler = MCPErrorHandler()
        
        @mcp_error_handler(error_handler, "request_id")
        def successful_function(request_id="test"):
            return {"result": "success"}
        
        result = successful_function(request_id="test-123")
        assert result == {"result": "success"}
    
    def test_error_decorator_exception(self):
        """Test decorator with exception"""
        error_handler = MCPErrorHandler()
        
        @mcp_error_handler(error_handler, "request_id")
        def failing_function(request_id="test"):
            raise ValueError("Test error")
        
        result = failing_function(request_id="test-123")
        
        # Should return error response
        assert "error" in result
        assert result["id"] == "test-123"
        assert result["error"]["code"] == MCPErrorCode.INVALID_PARAMS.value
    
    def test_error_decorator_mcp_exception(self):
        """Test decorator with MCP exception"""
        error_handler = MCPErrorHandler()
        
        @mcp_error_handler(error_handler, "request_id")
        def failing_with_mcp_exception(request_id="test"):
            raise ToolExecutionError("Tool failed", "test_tool")
        
        result = failing_with_mcp_exception(request_id="test-123")
        
        # Should preserve MCP exception details
        assert result["error"]["code"] == MCPErrorCode.TOOL_EXECUTION_ERROR.value
        assert "test_tool" in str(result["error"]["data"])


if __name__ == "__main__":
    pytest.main([__file__, "-v"])