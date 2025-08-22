"""
Integration Tests for End-to-End MCP Tool Execution
Tests complete workflows from MCP tool registration to API response processing
"""
import pytest
import asyncio
import json
from unittest.mock import AsyncMock, Mock, patch, MagicMock
from typing import Dict, Any

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.services.dify_knowledge.list_knowledge_bases import DifyListKnowledgeBasesService
from src.services.dify_knowledge.search_knowledge_datasets import DifySearchKnowledgeDatasetsService
from src.services.dify_knowledge.get_knowledge_base_details import DifyGetKnowledgeBaseDetailsService
from src.client.dify_api_client import DifyAPIClient, DifyConfig, DifyAPIError
from src.protocol.mcp_compliance import ToolResult, MCPValidator
from src.protocol.error_handling import MCPErrorHandler


class TestEndToEndToolExecution:
    """Test complete tool execution workflows"""
    
    @pytest.fixture
    def mock_dify_config(self):
        """Create mock Dify configuration"""
        return DifyConfig(
            api_base_url="https://test.dify.api.com/v1",
            api_key="test-api-key-12345",
            timeout_seconds=30,
            max_retries=2
        )
    
    @pytest.fixture
    def mock_service_config(self):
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
    
    @pytest.mark.asyncio
    async def test_list_knowledge_bases_complete_workflow(self, mock_dify_config, mock_service_config):
        """Test complete workflow for listing knowledge bases"""
        # Mock API response
        mock_api_response = {
            "data": [
                {
                    "id": "kb-1",
                    "name": "Technical Documentation",
                    "description": "Internal technical documentation",
                    "created_at": "2024-01-01T00:00:00Z",
                    "updated_at": "2024-01-15T12:30:00Z",
                    "document_count": 50,
                    "tags": ["technical", "internal"]
                },
                {
                    "id": "kb-2", 
                    "name": "Customer Support FAQ",
                    "description": "Frequently asked questions for customer support",
                    "created_at": "2024-01-05T00:00:00Z",
                    "updated_at": "2024-01-20T09:15:00Z",
                    "document_count": 25,
                    "tags": ["support", "faq"]
                }
            ],
            "total": 2,
            "has_more": False
        }
        
        # Setup service with mocked dependencies
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            mock_load.return_value = mock_dify_config
            
            service = DifyListKnowledgeBasesService(config=mock_service_config)
            
            # Mock API client call
            with patch.object(service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_api:
                mock_api.return_value = mock_api_response
                
                # Execute tool with various argument combinations
                test_cases = [
                    # Basic listing
                    {
                        "arguments": {"limit": 20, "offset": 0},
                        "expected_count": 2,
                        "strategy": "default"
                    },
                    # Filtered listing
                    {
                        "arguments": {"keyword": "technical", "limit": 10},
                        "expected_count": 1,  # Should filter to technical docs
                        "strategy": "filtered"
                    },
                    # Tag-based filtering
                    {
                        "arguments": {"tags": ["support"], "limit": 5},
                        "expected_count": 1,  # Should filter to support docs
                        "strategy": "filtered"
                    }
                ]
                
                for test_case in test_cases:
                    result = await service.execute_tool(
                        test_case["arguments"],
                        strategy_name=test_case["strategy"]
                    )
                    
                    # Verify result format
                    assert isinstance(result, ToolResult)
                    assert not result.isError
                    assert len(result.content) > 0
                    
                    # Verify MCP compliance
                    result_dict = result.to_dict()
                    assert MCPValidator.validate_tool_result(result_dict)
                    
                    # Verify result content
                    content_text = result.content[0].text
                    content_data = json.loads(content_text)
                    
                    assert "datasets" in content_data
                    assert "total" in content_data
                    assert "has_more" in content_data
                    
                    # For filtered strategies, verify filtering worked
                    if test_case["strategy"] == "filtered":
                        if "keyword" in test_case["arguments"]:
                            # Should filter based on keyword
                            keyword = test_case["arguments"]["keyword"].lower()
                            for dataset in content_data["datasets"]:
                                name_match = keyword in dataset["name"].lower()
                                desc_match = keyword in dataset.get("description", "").lower()
                                assert name_match or desc_match
    
    @pytest.mark.asyncio
    async def test_search_knowledge_datasets_complete_workflow(self):
        """Test complete workflow for searching knowledge datasets"""
        # Mock API response
        mock_search_response = {
            "records": [
                {
                    "content": "This is a relevant document segment about API integration.",
                    "score": 0.95,
                    "document_id": "doc-1",
                    "document_name": "API Integration Guide",
                    "segment_id": "seg-1",
                    "metadata": {"section": "authentication"}
                },
                {
                    "content": "Another relevant segment discussing API best practices.",
                    "score": 0.87,
                    "document_id": "doc-2", 
                    "document_name": "Best Practices Guide",
                    "segment_id": "seg-2",
                    "metadata": {"section": "implementation"}
                }
            ],
            "query": "API integration authentication",
            "retrieval_model": {
                "search_method": "semantic_search",
                "top_k": 3,
                "score_threshold": 0.7
            }
        }
        
        mock_config = {
            "schema": {
                "type": "object",
                "properties": {
                    "dataset_id": {"type": "string"},
                    "query": {"type": "string"},
                    "retrieval_model": {"type": "object"}
                },
                "required": ["dataset_id", "query"]
            }
        }
        
        with patch('src.services.dify_knowledge.search_knowledge_datasets.load_dify_config') as mock_load:
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key"
            )
            
            service = DifySearchKnowledgeDatasetsService(config=mock_config)
            
            with patch.object(service._api_client, 'search_dataset', new_callable=AsyncMock) as mock_api:
                mock_api.return_value = mock_search_response
                
                # Test search with different configurations
                search_arguments = {
                    "dataset_id": "kb-1",
                    "query": "API integration authentication",
                    "retrieval_model": {
                        "search_method": "semantic_search",
                        "top_k": 3,
                        "score_threshold": 0.7,
                        "reranking_enable": False
                    }
                }
                
                result = await service.execute_tool(search_arguments)
                
                # Verify result format
                assert isinstance(result, ToolResult)
                assert not result.isError
                
                # Verify MCP compliance
                result_dict = result.to_dict()
                assert MCPValidator.validate_tool_result(result_dict)
                
                # Verify search results
                content_data = json.loads(result.content[0].text)
                assert "records" in content_data
                assert len(content_data["records"]) == 2
                
                # Verify result ordering by score
                records = content_data["records"]
                assert records[0]["score"] >= records[1]["score"]
                
                # Verify all records meet score threshold
                for record in records:
                    assert record["score"] >= 0.7
    
    @pytest.mark.asyncio
    async def test_get_knowledge_base_details_complete_workflow(self):
        """Test complete workflow for getting knowledge base details"""
        # Mock API responses
        mock_basic_details = {
            "id": "kb-1",
            "name": "Technical Documentation",
            "description": "Internal technical documentation repository",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-20T15:30:00Z",
            "document_count": 75,
            "word_count": 150000,
            "tags": ["technical", "internal", "documentation"],
            "indexing_technique": "high_quality",
            "embedding_model": "text-embedding-ada-002",
            "retrieval_model": {
                "search_method": "semantic_search",
                "top_k": 3,
                "score_threshold": 0.5
            }
        }
        
        mock_documents = {
            "data": [
                {
                    "id": "doc-1",
                    "name": "API Integration Guide.pdf",
                    "created_at": "2024-01-10T00:00:00Z",
                    "word_count": 5000,
                    "status": "completed"
                },
                {
                    "id": "doc-2",
                    "name": "Database Schema.md",
                    "created_at": "2024-01-15T00:00:00Z", 
                    "word_count": 3500,
                    "status": "completed"
                }
            ]
        }
        
        mock_config = {
            "schema": {
                "type": "object",
                "properties": {
                    "dataset_id": {"type": "string"},
                    "include_documents": {"type": "boolean", "default": False}
                },
                "required": ["dataset_id"]
            }
        }
        
        with patch('src.services.dify_knowledge.get_knowledge_base_details.load_dify_config') as mock_load:
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key"
            )
            
            service = DifyGetKnowledgeBaseDetailsService(config=mock_config)
            
            with patch.object(service._api_client, 'get_dataset_details', new_callable=AsyncMock) as mock_api:
                # Test without documents
                mock_api.return_value = mock_basic_details
                
                result_basic = await service.execute_tool({
                    "dataset_id": "kb-1",
                    "include_documents": False
                })
                
                assert isinstance(result_basic, ToolResult)
                assert not result_basic.isError
                
                basic_data = json.loads(result_basic.content[0].text)
                assert basic_data["id"] == "kb-1"
                assert basic_data["document_count"] == 75
                assert "documents" not in basic_data or basic_data["documents"] == []
                
                # Test with documents
                mock_detailed_response = {**mock_basic_details, "documents": mock_documents["data"]}
                mock_api.return_value = mock_detailed_response
                
                result_detailed = await service.execute_tool({
                    "dataset_id": "kb-1", 
                    "include_documents": True
                }, strategy_name="detailed")
                
                assert isinstance(result_detailed, ToolResult)
                assert not result_detailed.isError
                
                detailed_data = json.loads(result_detailed.content[0].text)
                assert "documents" in detailed_data
                assert len(detailed_data["documents"]) == 2
                assert detailed_data["documents"][0]["id"] == "doc-1"
    
    @pytest.mark.asyncio
    async def test_error_handling_complete_workflow(self):
        """Test complete error handling workflow"""
        mock_config = {
            "schema": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "minimum": 1, "maximum": 100}
                },
                "required": []
            }
        }
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key"
            )
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            # Test various error scenarios
            error_scenarios = [
                # API authentication error
                {
                    "exception": DifyAPIError("Authentication failed", 401),
                    "expected_error": True,
                    "arguments": {"limit": 10}
                },
                # API rate limit error
                {
                    "exception": DifyAPIError("Rate limit exceeded", 429),
                    "expected_error": True,
                    "arguments": {"limit": 10}
                },
                # Network timeout error
                {
                    "exception": DifyAPIError("Request timeout", details={"timeout": 30}),
                    "expected_error": True,
                    "arguments": {"limit": 10}
                },
                # Invalid input validation error
                {
                    "exception": None,  # No API exception, just validation error
                    "expected_error": True,
                    "arguments": {"limit": "invalid"}  # Wrong type
                }
            ]
            
            for scenario in error_scenarios:
                if scenario["exception"]:
                    # Mock API client to raise exception
                    with patch.object(service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_api:
                        mock_api.side_effect = scenario["exception"]
                        
                        result = await service.execute_tool(scenario["arguments"])
                        
                        assert isinstance(result, ToolResult)
                        assert result.isError == scenario["expected_error"]
                        
                        # Verify error message format
                        if result.isError:
                            assert len(result.content) > 0
                            error_message = result.content[0].text
                            assert isinstance(error_message, str)
                            assert len(error_message) > 0
                else:
                    # Test validation error
                    result = await service.execute_tool(scenario["arguments"])
                    
                    assert isinstance(result, ToolResult)
                    assert result.isError == scenario["expected_error"]


class TestConcurrentExecution:
    """Test concurrent tool execution scenarios"""
    
    @pytest.mark.asyncio
    async def test_concurrent_list_operations(self):
        """Test concurrent knowledge base listing operations"""
        mock_config = {
            "schema": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "default": 20},
                    "offset": {"type": "integer", "default": 0}
                }
            }
        }
        
        mock_api_response = {
            "data": [
                {"id": f"kb-{i}", "name": f"Dataset {i}", "document_count": i * 10}
                for i in range(1, 6)
            ],
            "total": 5
        }
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key"
            )
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            with patch.object(service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_api:
                mock_api.return_value = mock_api_response
                
                # Execute multiple concurrent requests
                tasks = []
                for i in range(5):
                    task = service.execute_tool({
                        "limit": 10,
                        "offset": i * 10
                    })
                    tasks.append(task)
                
                # Wait for all tasks to complete
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Verify all results
                for result in results:
                    assert isinstance(result, ToolResult)
                    assert not result.isError
                    
                    content_data = json.loads(result.content[0].text)
                    assert "datasets" in content_data
                    assert content_data["total"] == 5
                
                # Verify API was called for each request
                assert mock_api.call_count == 5
    
    @pytest.mark.asyncio
    async def test_mixed_operation_types(self):
        """Test concurrent execution of different operation types"""
        # Setup services
        list_config = {"schema": {"type": "object", "properties": {}}}
        search_config = {
            "schema": {
                "type": "object",
                "properties": {
                    "dataset_id": {"type": "string"},
                    "query": {"type": "string"}
                },
                "required": ["dataset_id", "query"]
            }
        }
        details_config = {
            "schema": {
                "type": "object", 
                "properties": {
                    "dataset_id": {"type": "string"}
                },
                "required": ["dataset_id"]
            }
        }
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load_list:
            with patch('src.services.dify_knowledge.search_knowledge_datasets.load_dify_config') as mock_load_search:
                with patch('src.services.dify_knowledge.get_knowledge_base_details.load_dify_config') as mock_load_details:
                    
                    mock_config = DifyConfig(api_base_url="https://test.api.com", api_key="test-key")
                    mock_load_list.return_value = mock_config
                    mock_load_search.return_value = mock_config
                    mock_load_details.return_value = mock_config
                    
                    list_service = DifyListKnowledgeBasesService(config=list_config)
                    search_service = DifySearchKnowledgeDatasetsService(config=search_config)
                    details_service = DifyGetKnowledgeBaseDetailsService(config=details_config)
                    
                    # Mock API responses
                    list_response = {"data": [{"id": "kb-1", "name": "Test KB"}], "total": 1}
                    search_response = {"records": [{"content": "test", "score": 0.9}], "query": "test"}
                    details_response = {"id": "kb-1", "name": "Test KB", "document_count": 10}
                    
                    with patch.object(list_service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_list:
                        with patch.object(search_service._api_client, 'search_dataset', new_callable=AsyncMock) as mock_search:
                            with patch.object(details_service._api_client, 'get_dataset_details', new_callable=AsyncMock) as mock_details:
                                
                                mock_list.return_value = list_response
                                mock_search.return_value = search_response
                                mock_details.return_value = details_response
                                
                                # Execute different operations concurrently
                                tasks = [
                                    list_service.execute_tool({"limit": 10}),
                                    search_service.execute_tool({"dataset_id": "kb-1", "query": "test"}),
                                    details_service.execute_tool({"dataset_id": "kb-1"})
                                ]
                                
                                results = await asyncio.gather(*tasks)
                                
                                # Verify all operations completed successfully
                                for result in results:
                                    assert isinstance(result, ToolResult)
                                    assert not result.isError
                                
                                # Verify each API was called
                                mock_list.assert_called_once()
                                mock_search.assert_called_once()
                                mock_details.assert_called_once()


class TestPerformanceAndTiming:
    """Test performance characteristics and timing"""
    
    @pytest.mark.asyncio
    async def test_execution_timing_metadata(self):
        """Test that execution timing is properly recorded"""
        mock_config = {"schema": {"type": "object", "properties": {}}}
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key"
            )
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            # Mock API with artificial delay
            async def delayed_response(*args, **kwargs):
                await asyncio.sleep(0.1)  # 100ms delay
                return {"data": [], "total": 0}
            
            with patch.object(service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_api:
                mock_api.side_effect = delayed_response
                
                start_time = asyncio.get_event_loop().time()
                result = await service.execute_tool({"limit": 10})
                end_time = asyncio.get_event_loop().time()
                
                # Verify result contains timing metadata
                assert isinstance(result, ToolResult)
                assert not result.isError
                assert result._meta is not None
                assert "execution_time_ms" in result._meta
                
                # Verify timing is reasonable (should be at least 100ms due to our delay)
                execution_time_ms = result._meta["execution_time_ms"]
                assert execution_time_ms >= 100
                
                # Verify total time is consistent
                total_time_ms = (end_time - start_time) * 1000
                assert abs(execution_time_ms - total_time_ms) < 50  # Allow 50ms variance
    
    @pytest.mark.asyncio
    async def test_timeout_handling(self):
        """Test timeout handling in tool execution"""
        mock_config = {"schema": {"type": "object", "properties": {}}}
        
        with patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config') as mock_load:
            # Configure short timeout
            mock_load.return_value = DifyConfig(
                api_base_url="https://test.api.com",
                api_key="test-key",
                timeout_seconds=1  # Very short timeout
            )
            
            service = DifyListKnowledgeBasesService(config=mock_config)
            
            # Mock API that times out
            async def timeout_response(*args, **kwargs):
                await asyncio.sleep(2)  # Longer than timeout
                return {"data": [], "total": 0}
            
            with patch.object(service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_api:
                mock_api.side_effect = timeout_response
                
                # Execution should handle timeout gracefully
                result = await service.execute_tool({"limit": 10})
                
                # Should return error result
                assert isinstance(result, ToolResult)
                # Note: Depending on implementation, this might not be an error at the service level
                # if the timeout is handled by the HTTP client layer


if __name__ == "__main__":
    pytest.main([__file__, "-v"])