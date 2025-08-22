"""
Unit Tests for Dify Knowledge Services
Tests individual service strategies, business logic, and service integration
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, Mock, patch, MagicMock
from typing import Dict, Any
import json
import time

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.services.dify_knowledge.list_knowledge_bases import (
    DifyListKnowledgeBasesService,
    DifyListDefaultStrategy,
    DifyListFilteredStrategy
)
from src.services.dify_knowledge.search_knowledge_datasets import (
    DifySearchKnowledgeDatasetsService
)
from src.services.dify_knowledge.get_knowledge_base_details import (
    DifyGetKnowledgeBaseDetailsService
)
from src.services.base.service_enhanced import BaseService, ServiceResponse, ServiceStatus
from src.client.dify_api_client import DifyAPIClient, DifyConfig, DifyAPIError
from src.protocol.mcp_compliance import ToolResult


class TestDifyListDefaultStrategy:
    """Test default listing strategy"""
    
    @pytest.fixture
    def mock_api_client(self):
        """Create mock API client"""
        client = Mock(spec=DifyAPIClient)
        client.list_datasets = AsyncMock()
        return client
    
    @pytest.fixture
    def strategy(self, mock_api_client):
        """Create test strategy"""
        return DifyListDefaultStrategy(mock_api_client)
    
    @pytest.mark.asyncio
    async def test_execute_success(self, strategy, mock_api_client):
        """Test successful strategy execution"""
        # Mock API response
        mock_api_response = {
            "data": [
                {
                    "id": "dataset-1",
                    "name": "Test Dataset 1",
                    "description": "First test dataset",
                    "created_at": "2024-01-01T00:00:00Z",
                    "updated_at": "2024-01-02T00:00:00Z",
                    "document_count": 10,
                    "tags": ["test", "demo"]
                }
            ],
            "total": 1
        }
        
        mock_api_client.list_datasets.return_value = mock_api_response
        
        # Execute strategy
        arguments = {"limit": 20, "offset": 0}
        context = {"service_name": "test", "strategy": "default"}
        
        result = await strategy.execute(arguments, context)
        
        # Verify result
        assert isinstance(result, ServiceResponse)
        assert result.status == ServiceStatus.SUCCESS
        assert "成功获取知识库列表" in result.message
        assert result.data["total"] == 1
        assert len(result.data["datasets"]) == 1
        assert result.data["datasets"][0]["id"] == "dataset-1"
        
        # Verify API was called correctly
        mock_api_client.list_datasets.assert_called_once_with({
            "limit": 20,
            "offset": 0
        })
    
    @pytest.mark.asyncio
    async def test_execute_with_defaults(self, strategy, mock_api_client):
        """Test strategy execution with default parameters"""
        mock_api_client.list_datasets.return_value = {"data": [], "total": 0}
        
        arguments = {}  # No parameters provided
        context = {}
        
        result = await strategy.execute(arguments, context)
        
        # Should use default values
        mock_api_client.list_datasets.assert_called_once_with({
            "limit": 20,  # Default limit
            "offset": 0   # Default offset
        })
    
    @pytest.mark.asyncio
    async def test_execute_api_error(self, strategy, mock_api_client):
        """Test strategy execution with API error"""
        mock_api_client.list_datasets.side_effect = DifyAPIError("API Error", 500)
        
        arguments = {"limit": 10}
        context = {}
        
        result = await strategy.execute(arguments, context)
        
        assert result.status == ServiceStatus.ERROR
        assert "获取知识库列表失败" in result.message
        assert "API Error" in result.message
    
    @pytest.mark.asyncio
    async def test_execute_unexpected_error(self, strategy, mock_api_client):
        """Test strategy execution with unexpected error"""
        mock_api_client.list_datasets.side_effect = ValueError("Unexpected error")
        
        arguments = {"limit": 10}
        context = {}
        
        result = await strategy.execute(arguments, context)
        
        assert result.status == ServiceStatus.ERROR
        assert "列表检索执行失败" in result.message
    
    def test_format_response(self, strategy):
        """Test response formatting"""
        api_data = {
            "data": [
                {
                    "id": "dataset-1",
                    "name": "Test Dataset",
                    "description": "Test description",
                    "created_at": "2024-01-01T00:00:00Z",
                    "updated_at": "2024-01-02T00:00:00Z",
                    "document_count": 5,
                    "tags": ["test"]
                }
            ],
            "total": 1
        }
        
        arguments = {"limit": 10, "offset": 0}
        
        result = strategy._format_response(api_data, arguments)
        
        assert result["total"] == 1
        assert result["has_more"] == False
        assert result["current_offset"] == 0
        assert result["limit"] == 10
        assert len(result["datasets"]) == 1
        
        dataset = result["datasets"][0]
        assert dataset["id"] == "dataset-1"
        assert dataset["name"] == "Test Dataset"
        assert dataset["document_count"] == 5


class TestDifyListFilteredStrategy:
    """Test filtered listing strategy"""
    
    @pytest.fixture
    def mock_api_client(self):
        """Create mock API client"""
        client = Mock(spec=DifyAPIClient)
        client.list_datasets = AsyncMock()
        return client
    
    @pytest.fixture
    def strategy(self, mock_api_client):
        """Create test strategy"""
        return DifyListFilteredStrategy(mock_api_client)
    
    @pytest.mark.asyncio
    async def test_execute_with_keyword_filter(self, strategy, mock_api_client):
        """Test filtered strategy with keyword"""
        mock_api_response = {
            "data": [
                {
                    "id": "dataset-1",
                    "name": "Important Documentation",
                    "description": "Very important docs",
                    "tags": ["docs"]
                }
            ],
            "total": 1
        }
        
        mock_api_client.list_datasets.return_value = mock_api_response
        
        arguments = {
            "keyword": "important",
            "limit": 10,
            "offset": 0
        }
        context = {}
        
        result = await strategy.execute(arguments, context)
        
        assert result.status == ServiceStatus.SUCCESS
        assert "应用筛选" in result.message
        assert "关键词: important" in result.message
        
        # Verify API called with filters
        mock_api_client.list_datasets.assert_called_once_with({
            "limit": 10,
            "offset": 0,
            "keyword": "important",
            "tags": []
        })
    
    @pytest.mark.asyncio
    async def test_execute_with_tag_filter(self, strategy, mock_api_client):
        """Test filtered strategy with tags"""
        mock_api_response = {
            "data": [
                {
                    "id": "dataset-1",
                    "name": "Test Dataset",
                    "tags": ["important", "docs"]
                },
                {
                    "id": "dataset-2",
                    "name": "Another Dataset",
                    "tags": ["demo", "test"]
                }
            ],
            "total": 2
        }
        
        mock_api_client.list_datasets.return_value = mock_api_response
        
        arguments = {
            "tags": ["important"],
            "limit": 10
        }
        context = {}
        
        result = await strategy.execute(arguments, context)
        
        assert result.status == ServiceStatus.SUCCESS
        assert "标签: important" in result.message
    
    def test_apply_additional_filters_keyword(self, strategy):
        """Test client-side keyword filtering"""
        response_data = {
            "data": [
                {
                    "id": "dataset-1",
                    "name": "Important Documentation",
                    "description": "Very important"
                },
                {
                    "id": "dataset-2", 
                    "name": "Test Data",
                    "description": "Just testing"
                }
            ],
            "total": 2
        }
        
        arguments = {"keyword": "important"}
        
        result = strategy._apply_additional_filters(response_data, arguments)
        
        # Should filter to only datasets containing "important"
        assert len(result["data"]) == 1
        assert result["data"][0]["id"] == "dataset-1"
        assert result["total"] == 1
    
    def test_apply_additional_filters_tags(self, strategy):
        """Test client-side tag filtering"""
        response_data = {
            "data": [
                {
                    "id": "dataset-1",
                    "name": "Dataset 1",
                    "tags": ["Important", "Docs"]
                },
                {
                    "id": "dataset-2",
                    "name": "Dataset 2", 
                    "tags": ["Demo", "Test"]
                }
            ],
            "total": 2
        }
        
        arguments = {"tags": ["important"]}  # Lowercase input
        
        result = strategy._apply_additional_filters(response_data, arguments)
        
        # Should match case-insensitively
        assert len(result["data"]) == 1
        assert result["data"][0]["id"] == "dataset-1"
    
    def test_get_filter_info(self, strategy):
        """Test filter information generation"""
        # Test with keyword only
        args1 = {"keyword": "test"}
        info1 = strategy._get_filter_info(args1)
        assert info1 == "应用筛选: 关键词: test"
        
        # Test with tags only
        args2 = {"tags": ["tag1", "tag2"]}
        info2 = strategy._get_filter_info(args2)
        assert info2 == "应用筛选: 标签: tag1, tag2"
        
        # Test with both
        args3 = {"keyword": "test", "tags": ["tag1"]}
        info3 = strategy._get_filter_info(args3)
        assert "关键词: test" in info3
        assert "标签: tag1" in info3
        
        # Test with no filters
        args4 = {}
        info4 = strategy._get_filter_info(args4)
        assert info4 == "无筛选条件"


class TestDifyListKnowledgeBasesService:
    """Test list knowledge bases service"""
    
    @pytest.fixture
    def mock_config(self):
        """Create mock service configuration"""
        return {
            "schema": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
                    "offset": {"type": "integer", "minimum": 0, "default": 0}
                },
                "required": []
            }
        }
    
    @patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config')
    def test_service_initialization(self, mock_load_config, mock_config):
        """Test service initialization"""
        # Mock Dify config loading
        mock_dify_config = DifyConfig(
            api_base_url="https://test.api.com",
            api_key="test-key"
        )
        mock_load_config.return_value = mock_dify_config
        
        # Create service
        service = DifyListKnowledgeBasesService(config=mock_config)
        
        # Verify initialization
        assert service.service_name == "dify_list_knowledge_bases"
        assert len(service.strategies) == 2  # default and filtered
        assert "default" in service.strategies
        assert "filtered" in service.strategies
        assert service.default_strategy in ["default", "filtered"]
        
        mock_load_config.assert_called_once()
    
    @patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config')
    def test_service_initialization_config_error(self, mock_load_config):
        """Test service initialization with configuration error"""
        mock_load_config.side_effect = ValueError("Configuration error")
        
        with pytest.raises(Exception):  # Should raise MCPException
            DifyListKnowledgeBasesService()
    
    @patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config')
    @pytest.mark.asyncio
    async def test_execute_tool_success(self, mock_load_config, mock_config):
        """Test successful tool execution"""
        # Setup mocks
        mock_dify_config = DifyConfig(api_base_url="https://test.api.com", api_key="test-key")
        mock_load_config.return_value = mock_dify_config
        
        service = DifyListKnowledgeBasesService(config=mock_config)
        
        # Mock the strategy execution
        mock_response = ServiceResponse.success(
            data={"datasets": [], "total": 0, "has_more": False},
            message="Success",
            strategy="default"
        )
        
        with patch.object(service.strategies["default"], "execute", new_callable=AsyncMock) as mock_execute:
            mock_execute.return_value = mock_response
            
            result = await service.execute_tool({"limit": 10})
            
            assert isinstance(result, ToolResult)
            assert not result.isError
            assert len(result.content) > 0
            
            mock_execute.assert_called_once()
    
    @patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config')
    @pytest.mark.asyncio
    async def test_execute_tool_validation_error(self, mock_load_config, mock_config):
        """Test tool execution with validation error"""
        mock_dify_config = DifyConfig(api_base_url="https://test.api.com", api_key="test-key")
        mock_load_config.return_value = mock_dify_config
        
        # Add required field to schema for validation test
        test_config = dict(mock_config)
        test_config["schema"]["required"] = ["dataset_id"]
        
        service = DifyListKnowledgeBasesService(config=test_config)
        
        # Call without required parameter
        result = await service.execute_tool({})
        
        assert isinstance(result, ToolResult)
        assert result.isError
        assert "缺少必需参数" in result.content[0].text
    
    @patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config')
    @pytest.mark.asyncio
    async def test_execute_tool_type_validation(self, mock_load_config, mock_config):
        """Test tool execution with type validation error"""
        mock_dify_config = DifyConfig(api_base_url="https://test.api.com", api_key="test-key")
        mock_load_config.return_value = mock_dify_config
        
        service = DifyListKnowledgeBasesService(config=mock_config)
        
        # Call with wrong parameter type
        result = await service.execute_tool({"limit": "invalid"})
        
        assert isinstance(result, ToolResult)
        assert result.isError
        assert "类型错误" in result.content[0].text
    
    @patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config')
    @pytest.mark.asyncio
    async def test_strategy_selection(self, mock_load_config, mock_config):
        """Test strategy selection"""
        mock_dify_config = DifyConfig(api_base_url="https://test.api.com", api_key="test-key")
        mock_load_config.return_value = mock_dify_config
        
        service = DifyListKnowledgeBasesService(config=mock_config)
        
        # Test default strategy selection
        default_strategy = service._get_strategy(None)
        assert default_strategy.name in ["default", "filtered"]
        
        # Test explicit strategy selection
        filtered_strategy = service._get_strategy("filtered")
        assert filtered_strategy.name == "filtered"
        
        # Test invalid strategy
        with pytest.raises(ValueError):
            service._get_strategy("nonexistent")
    
    def test_load_service_config(self):
        """Test service configuration loading"""
        service = DifyListKnowledgeBasesService.__new__(DifyListKnowledgeBasesService)
        
        # Test with registry file (mocked)
        mock_registry = {
            "services": {
                "dify_list_knowledge_bases": {
                    "schema": {"type": "object", "properties": {}}
                }
            }
        }
        
        with patch('builtins.open', mock_open_helper(json.dumps(mock_registry))):
            with patch('os.path.exists', return_value=True):
                config = service._load_service_config()
                
                assert "schema" in config
        
        # Test without registry file (defaults)
        with patch('os.path.exists', return_value=False):
            config = service._load_service_config()
            
            assert "schema" in config
            assert "properties" in config["schema"]


class TestServiceIntegration:
    """Test service integration patterns"""
    
    @pytest.mark.asyncio
    async def test_service_context_manager(self):
        """Test service async context manager"""
        mock_config = {"schema": {"type": "object", "properties": {}}}
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            mock_load.return_value = DifyConfig(api_base_url="https://test.api.com", api_key="test-key")
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            # Test context manager
            async with service as s:
                assert s is service
                # API client should be initialized
                assert service._api_client is not None
    
    @pytest.mark.asyncio
    async def test_service_health_check(self):
        """Test service health check"""
        mock_config = {"schema": {"type": "object", "properties": {}}}
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            mock_load.return_value = DifyConfig(api_base_url="https://test.api.com", api_key="test-key")
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            # Mock API client health check
            mock_health_result = {"status": "healthy", "api_accessible": True}
            with patch.object(service._api_client, 'health_check', new_callable=AsyncMock) as mock_health:
                mock_health.return_value = mock_health_result
                
                result = await service.health_check()
                
                assert result["status"] == "healthy"
                assert result["api_accessible"] == True


def mock_open_helper(content):
    """Helper function for mocking file operations"""
    from unittest.mock import mock_open
    return mock_open(read_data=content)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])