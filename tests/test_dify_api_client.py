"""
Unit Tests for Dify API Client
Tests HTTP client functionality, authentication, retry logic, and error handling
"""
import pytest
import asyncio
import aiohttp
from unittest.mock import AsyncMock, Mock, patch, MagicMock
from typing import Dict, Any
import json
import time

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.client.dify_api_client import (
    DifyAPIClient, 
    DifyConfig, 
    DifyAPIError, 
    DifyAuthenticationError, 
    DifyRateLimitError,
    RetryPolicy,
    load_dify_config
)


class TestDifyConfig:
    """Test Dify configuration data class"""
    
    def test_config_creation_with_defaults(self):
        """Test configuration creation with default values"""
        config = DifyConfig(
            api_base_url="https://test.api.com",
            api_key="test-key"
        )
        
        assert config.api_base_url == "https://test.api.com"
        assert config.api_key == "test-key"
        assert config.timeout_seconds == 30
        assert config.max_retries == 3
        assert config.retry_backoff_factor == 2.0
        assert config.retry_on_status == [429, 500, 502, 503, 504]
    
    def test_config_creation_with_custom_values(self):
        """Test configuration creation with custom values"""
        config = DifyConfig(
            api_base_url="https://custom.api.com",
            api_key="custom-key",
            timeout_seconds=60,
            max_retries=5,
            retry_backoff_factor=1.5,
            retry_on_status=[500, 502]
        )
        
        assert config.timeout_seconds == 60
        assert config.max_retries == 5
        assert config.retry_backoff_factor == 1.5
        assert config.retry_on_status == [500, 502]


class TestRetryPolicy:
    """Test retry policy logic"""
    
    def test_retry_policy_creation(self):
        """Test retry policy initialization"""
        policy = RetryPolicy(
            max_retries=3,
            backoff_factor=2.0,
            retry_on_status=[429, 500]
        )
        
        assert policy.max_retries == 3
        assert policy.backoff_factor == 2.0
        assert policy.retry_on_status == {429, 500}
    
    def test_should_retry_with_status_codes(self):
        """Test retry decision based on HTTP status codes"""
        policy = RetryPolicy(3, 2.0, [429, 500, 502])
        
        # Should retry on configured status codes
        assert policy.should_retry(0, 429, None) == True
        assert policy.should_retry(1, 500, None) == True
        assert policy.should_retry(2, 502, None) == True
        
        # Should not retry on non-configured status codes
        assert policy.should_retry(0, 404, None) == False
        assert policy.should_retry(1, 400, None) == False
        
        # Should not retry when max attempts reached
        assert policy.should_retry(3, 500, None) == False
        assert policy.should_retry(5, 429, None) == False
    
    def test_should_retry_with_exceptions(self):
        """Test retry decision based on exceptions"""
        policy = RetryPolicy(3, 2.0, [500])
        
        # Should retry on network exceptions
        assert policy.should_retry(0, None, aiohttp.ClientError()) == True
        assert policy.should_retry(1, None, asyncio.TimeoutError()) == True
        
        # Should not retry on other exceptions
        assert policy.should_retry(0, None, ValueError()) == False
        assert policy.should_retry(1, None, KeyError()) == False
    
    def test_backoff_delay_calculation(self):
        """Test exponential backoff delay calculation"""
        policy = RetryPolicy(5, 2.0, [500])
        
        # Test exponential backoff
        assert policy.get_backoff_delay(0) == 1.0  # 2^0
        assert policy.get_backoff_delay(1) == 2.0  # 2^1
        assert policy.get_backoff_delay(2) == 4.0  # 2^2
        assert policy.get_backoff_delay(3) == 8.0  # 2^3
        
        # Test max delay cap (60 seconds)
        assert policy.get_backoff_delay(10) == 60.0


class TestDifyAPIClient:
    """Test Dify API Client functionality"""
    
    @pytest.fixture
    def config(self):
        """Create test configuration"""
        return DifyConfig(
            api_base_url="https://test.dify.api",
            api_key="test-api-key-12345",
            timeout_seconds=30,
            max_retries=2
        )
    
    @pytest.fixture
    def client(self, config):
        """Create test client"""
        return DifyAPIClient(config)
    
    def test_client_initialization(self, client, config):
        """Test client initialization"""
        assert client.config == config
        assert client.session is None
        assert isinstance(client.retry_policy, RetryPolicy)
        assert client.retry_policy.max_retries == 2
    
    def test_default_headers(self, client):
        """Test default headers generation"""
        headers = client._get_default_headers()
        
        expected_headers = {
            "Authorization": "Bearer test-api-key-12345",
            "Content-Type": "application/json",
            "User-Agent": "dify-knowledge-mcp-server/1.0.0",
            "Accept": "application/json"
        }
        
        assert headers == expected_headers
    
    @pytest.mark.asyncio
    async def test_session_creation(self, client):
        """Test HTTP session creation"""
        await client._ensure_session()
        
        assert client.session is not None
        assert isinstance(client.session, aiohttp.ClientSession)
        assert not client.session.closed
        
        await client.close()
        assert client.session.closed
    
    @pytest.mark.asyncio
    async def test_context_manager(self, client):
        """Test async context manager functionality"""
        async with client as c:
            assert c.session is not None
            assert not c.session.closed
        
        # Session should be closed after context exit
        assert client.session.closed
    
    @pytest.mark.asyncio
    async def test_list_datasets_success(self, client):
        """Test successful datasets listing"""
        mock_response_data = {
            "data": [
                {
                    "id": "dataset-1",
                    "name": "Test Dataset 1",
                    "description": "First test dataset",
                    "document_count": 10,
                    "tags": ["test", "demo"]
                }
            ],
            "total": 1,
            "has_more": False
        }
        
        with patch.object(client, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response_data
            
            result = await client.list_datasets({"limit": 10, "offset": 0})
            
            assert result == mock_response_data
            mock_request.assert_called_once_with(
                "GET", 
                "/datasets", 
                params={"limit": 10, "page": 1}
            )
    
    @pytest.mark.asyncio
    async def test_list_datasets_with_filtering(self, client):
        """Test datasets listing with tag filtering"""
        mock_response_data = {
            "data": [
                {
                    "id": "dataset-1",
                    "name": "Test Dataset 1",
                    "tags": ["important", "docs"]
                },
                {
                    "id": "dataset-2", 
                    "name": "Test Dataset 2",
                    "tags": ["demo", "test"]
                }
            ],
            "total": 2
        }
        
        with patch.object(client, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response_data
            
            # Test tag filtering
            result = await client.list_datasets({
                "limit": 10,
                "tags": ["important"]
            })
            
            # Should filter to only datasets with "important" tag
            assert len(result["data"]) == 1
            assert result["data"][0]["id"] == "dataset-1"
            assert result["total"] == 1
    
    @pytest.mark.asyncio
    async def test_search_dataset_success(self, client):
        """Test successful dataset search"""
        dataset_id = "test-dataset-123"
        query_params = {
            "query": "test search query",
            "retrieval_model": {
                "search_method": "semantic_search",
                "top_k": 5,
                "score_threshold": 0.7
            }
        }
        
        mock_response_data = {
            "records": [
                {
                    "content": "Test content 1",
                    "score": 0.9,
                    "document_id": "doc-1",
                    "segment_id": "seg-1"
                }
            ],
            "query": "test search query"
        }
        
        with patch.object(client, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response_data
            
            result = await client.search_dataset(dataset_id, query_params)
            
            assert result == mock_response_data
            mock_request.assert_called_once_with(
                "POST",
                f"/datasets/{dataset_id}/hit-testing",
                json={
                    "query": "test search query",
                    "retrieval_model": {
                        "search_method": "semantic_search",
                        "top_k": 5,
                        "score_threshold": 0.7
                    }
                }
            )
    
    @pytest.mark.asyncio
    async def test_search_dataset_validation_errors(self, client):
        """Test search dataset input validation"""
        # Test empty dataset_id
        with pytest.raises(ValueError, match="dataset_id不能为空"):
            await client.search_dataset("", {"query": "test"})
        
        # Test missing query
        with pytest.raises(ValueError, match="查询内容不能为空"):
            await client.search_dataset("dataset-1", {})
    
    @pytest.mark.asyncio
    async def test_get_dataset_details_basic(self, client):
        """Test basic dataset details retrieval"""
        dataset_id = "test-dataset-123"
        mock_response_data = {
            "id": dataset_id,
            "name": "Test Dataset",
            "description": "Test description",
            "document_count": 25,
            "created_at": "2024-01-01T00:00:00Z"
        }
        
        with patch.object(client, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response_data
            
            result = await client.get_dataset_details(dataset_id, include_documents=False)
            
            assert result == mock_response_data
            mock_request.assert_called_once_with("GET", f"/datasets/{dataset_id}")
    
    @pytest.mark.asyncio
    async def test_get_dataset_details_with_documents(self, client):
        """Test dataset details retrieval with documents"""
        dataset_id = "test-dataset-123"
        
        mock_basic_info = {
            "id": dataset_id,
            "name": "Test Dataset",
            "document_count": 2
        }
        
        mock_documents = {
            "data": [
                {"id": "doc-1", "name": "Document 1"},
                {"id": "doc-2", "name": "Document 2"}
            ]
        }
        
        with patch.object(client, '_make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = [mock_basic_info, mock_documents]
            
            result = await client.get_dataset_details(dataset_id, include_documents=True)
            
            assert result["id"] == dataset_id
            assert result["documents"] == mock_documents["data"]
            assert mock_request.call_count == 2
    
    @pytest.mark.asyncio
    async def test_get_dataset_details_documents_error_handling(self, client):
        """Test graceful handling of document retrieval errors"""
        dataset_id = "test-dataset-123"
        
        mock_basic_info = {
            "id": dataset_id,
            "name": "Test Dataset"
        }
        
        with patch.object(client, '_make_request', new_callable=AsyncMock) as mock_request:
            # First call succeeds, second call fails
            mock_request.side_effect = [mock_basic_info, DifyAPIError("Documents not available")]
            
            result = await client.get_dataset_details(dataset_id, include_documents=True)
            
            assert result["id"] == dataset_id
            assert result["documents"] == []  # Empty list on error
    
    @pytest.mark.asyncio
    async def test_make_request_success(self, client):
        """Test successful HTTP request"""
        mock_response_data = {"status": "success", "data": ["item1", "item2"]}
        
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value=mock_response_data)
        
        mock_session = AsyncMock()
        mock_session.request.return_value.__aenter__.return_value = mock_response
        
        client.session = mock_session
        
        result = await client._make_request("GET", "/test", params={"limit": 10})
        
        assert result == mock_response_data
        mock_session.request.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_make_request_authentication_error(self, client):
        """Test authentication error handling"""
        mock_response = AsyncMock()
        mock_response.status = 401
        mock_response.json = AsyncMock(return_value={"message": "Invalid API key"})
        
        mock_session = AsyncMock()
        mock_session.request.return_value.__aenter__.return_value = mock_response
        
        client.session = mock_session
        
        with pytest.raises(DifyAuthenticationError):
            await client._make_request("GET", "/test")
    
    @pytest.mark.asyncio
    async def test_make_request_rate_limit_error(self, client):
        """Test rate limit error handling"""
        mock_response = AsyncMock()
        mock_response.status = 429
        mock_response.json = AsyncMock(return_value={"message": "Rate limit exceeded"})
        
        mock_session = AsyncMock()
        mock_session.request.return_value.__aenter__.return_value = mock_response
        
        client.session = mock_session
        
        with pytest.raises(DifyRateLimitError):
            await client._make_request("GET", "/test")
    
    @pytest.mark.asyncio
    async def test_make_request_retry_logic(self, client):
        """Test retry logic for transient errors"""
        # Configure client for 2 retries
        client.config.max_retries = 2
        client.retry_policy = RetryPolicy(2, 1.0, [500])
        
        # Mock responses: first two fail, third succeeds
        mock_responses = [
            AsyncMock(status=500, json=AsyncMock(return_value={"error": "Server error"})),
            AsyncMock(status=500, json=AsyncMock(return_value={"error": "Server error"})),
            AsyncMock(status=200, json=AsyncMock(return_value={"status": "success"}))
        ]
        
        mock_session = AsyncMock()
        mock_session.request.return_value.__aenter__.side_effect = mock_responses
        
        client.session = mock_session
        
        # Should eventually succeed after retries
        with patch('asyncio.sleep', new_callable=AsyncMock):  # Mock sleep to speed up test
            result = await client._make_request("GET", "/test")
        
        assert result == {"status": "success"}
        assert mock_session.request.call_count == 3
    
    @pytest.mark.asyncio
    async def test_make_request_network_error_retry(self, client):
        """Test retry logic for network errors"""
        client.config.max_retries = 1
        client.retry_policy = RetryPolicy(1, 1.0, [500])
        
        mock_session = AsyncMock()
        # First call raises network error, second succeeds
        mock_response = AsyncMock()
        mock_response.__aenter__.return_value.json.return_value = {"success": True}
        mock_session.request.side_effect = [
            aiohttp.ClientError("Network error"),
            mock_response
        ]
        
        client.session = mock_session
        
        with patch('asyncio.sleep', new_callable=AsyncMock):
            with pytest.raises(DifyAPIError, match="网络请求失败"):
                await client._make_request("GET", "/test")
    
    @pytest.mark.asyncio
    async def test_health_check_success(self, client):
        """Test successful health check"""
        mock_response = {"data": [], "total": 0}
        
        with patch.object(client, 'list_datasets', new_callable=AsyncMock) as mock_list:
            mock_list.return_value = mock_response
            
            result = await client.health_check()
            
            assert result["status"] == "healthy"
            assert result["api_accessible"] == True
            mock_list.assert_called_once_with({"limit": 1})
    
    @pytest.mark.asyncio
    async def test_health_check_failure(self, client):
        """Test health check failure"""
        with patch.object(client, 'list_datasets', new_callable=AsyncMock) as mock_list:
            mock_list.side_effect = DifyAPIError("API unavailable")
            
            result = await client.health_check()
            
            assert result["status"] == "unhealthy"
            assert result["api_accessible"] == False
            assert "API unavailable" in result["error"]


class TestConfigurationLoading:
    """Test configuration loading from environment variables"""
    
    def test_load_dify_config_success(self):
        """Test successful configuration loading"""
        env_vars = {
            "DIFY_API_KEY": "test-key-123",
            "DIFY_API_BASE_URL": "https://custom.api.com",
            "DIFY_TIMEOUT": "45",
            "DIFY_MAX_RETRIES": "5",
            "DIFY_RETRY_BACKOFF": "1.5"
        }
        
        with patch.dict(os.environ, env_vars):
            config = load_dify_config()
            
            assert config.api_key == "test-key-123"
            assert config.api_base_url == "https://custom.api.com"
            assert config.timeout_seconds == 45
            assert config.max_retries == 5
            assert config.retry_backoff_factor == 1.5
    
    def test_load_dify_config_defaults(self):
        """Test configuration loading with defaults"""
        env_vars = {
            "DIFY_API_KEY": "test-key-123"
        }
        
        with patch.dict(os.environ, env_vars, clear=True):
            config = load_dify_config()
            
            assert config.api_key == "test-key-123"
            assert config.api_base_url == "https://api.dify.ai/v1"  # Default
            assert config.timeout_seconds == 30  # Default
            assert config.max_retries == 3  # Default
    
    def test_load_dify_config_missing_api_key(self):
        """Test configuration loading without API key"""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="DIFY_API_KEY环境变量未设置"):
                load_dify_config()


class TestErrorHandling:
    """Test error handling and custom exceptions"""
    
    def test_dify_api_error_creation(self):
        """Test DifyAPIError creation"""
        error = DifyAPIError("Test error", 400, {"detail": "Bad request"})
        
        assert str(error) == "Test error"
        assert error.status_code == 400
        assert error.response_data == {"detail": "Bad request"}
    
    def test_dify_authentication_error(self):
        """Test DifyAuthenticationError creation"""
        error = DifyAuthenticationError()
        
        assert "API认证失败" in str(error)
        assert error.status_code == 401
    
    def test_dify_rate_limit_error(self):
        """Test DifyRateLimitError creation"""
        error = DifyRateLimitError(retry_after=120)
        
        assert "请求频率超限" in str(error)
        assert error.status_code == 429
        assert error.retry_after == 120


if __name__ == "__main__":
    pytest.main([__file__, "-v"])