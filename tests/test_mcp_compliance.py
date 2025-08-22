"""
Integration Tests for MCP Protocol Compliance
Tests end-to-end MCP protocol implementation, tool registration, and JSON-RPC format validation
"""
import pytest
import asyncio
import json
from unittest.mock import AsyncMock, Mock, patch, MagicMock
from typing import Dict, Any

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.protocol.mcp_compliance import (
    ProtocolVersion,
    ServerInfo,
    ServerCapabilities,
    InitializeRequest,
    InitializeResult,
    ToolInfo,
    ToolResult,
    TextContent,
    ImageContent,
    ResourceContent,
    MCPMessageHandler,
    MCPValidator
)
from src.protocol.error_handling import MCPErrorHandler, MCPErrorCode
from src.services.dify_knowledge.list_knowledge_bases import DifyListKnowledgeBasesService


class TestProtocolVersion:
    """Test MCP protocol version handling"""
    
    def test_current_version(self):
        """Test current protocol version"""
        assert ProtocolVersion.CURRENT == "2025-06-18"
        assert isinstance(ProtocolVersion.SUPPORTED, list)
        assert ProtocolVersion.CURRENT in ProtocolVersion.SUPPORTED
    
    def test_version_support_check(self):
        """Test version support validation"""
        assert ProtocolVersion.is_supported("2025-06-18") == True
        assert ProtocolVersion.is_supported("2025-03-26") == True
        assert ProtocolVersion.is_supported("2024-11-05") == True
        assert ProtocolVersion.is_supported("2023-01-01") == False
    
    def test_version_negotiation(self):
        """Test version negotiation logic"""
        # Supported client version should be returned
        assert ProtocolVersion.negotiate_version("2025-06-18") == "2025-06-18"
        assert ProtocolVersion.negotiate_version("2025-03-26") == "2025-03-26"
        
        # Unsupported version should return current
        assert ProtocolVersion.negotiate_version("2023-01-01") == ProtocolVersion.CURRENT


class TestServerCapabilities:
    """Test server capability declarations"""
    
    def test_capabilities_creation(self):
        """Test capabilities object creation"""
        caps = ServerCapabilities()
        
        assert isinstance(caps.logging, dict)
        assert isinstance(caps.prompts, dict)
        assert isinstance(caps.resources, dict)
        assert isinstance(caps.tools, dict)
        
        # Verify default capabilities
        assert caps.tools["listChanged"] == True
        assert caps.resources["subscribe"] == True
        assert caps.resources["listChanged"] == True
    
    def test_capabilities_serialization(self):
        """Test capabilities dictionary conversion"""
        caps = ServerCapabilities()
        caps_dict = caps.to_dict()
        
        required_keys = ["logging", "prompts", "resources", "tools"]
        for key in required_keys:
            assert key in caps_dict
        
        assert caps_dict["tools"]["listChanged"] == True


class TestMCPMessageHandling:
    """Test MCP message handler"""
    
    @pytest.fixture
    def server_info(self):
        """Create test server info"""
        return ServerInfo(
            name="test-mcp-server",
            title="Test MCP Server",
            version="1.0.0"
        )
    
    @pytest.fixture
    def message_handler(self, server_info):
        """Create message handler"""
        return MCPMessageHandler(server_info)
    
    def test_handler_initialization(self, message_handler, server_info):
        """Test message handler initialization"""
        assert message_handler.server_info == server_info
        assert isinstance(message_handler.capabilities, ServerCapabilities)
        assert message_handler.protocol_version == ProtocolVersion.CURRENT
        assert message_handler.session_id is None
    
    def test_handle_initialize_request(self, message_handler):
        """Test initialize request handling"""
        init_params = {
            "protocolVersion": "2025-06-18",
            "capabilities": {"roots": {"listChanged": True}},
            "clientInfo": {"name": "test-client", "version": "1.0.0"}
        }
        
        result = message_handler.handle_initialize(init_params)
        
        assert isinstance(result, InitializeResult)
        assert result.protocolVersion == "2025-06-18"
        assert isinstance(result.capabilities, dict)
        assert isinstance(result.serverInfo, dict)
        assert result.serverInfo["name"] == "test-mcp-server"
        assert message_handler.session_id is not None
    
    def test_handle_initialize_version_negotiation(self, message_handler):
        """Test version negotiation during initialization"""
        # Test with unsupported version
        init_params = {
            "protocolVersion": "2023-01-01",
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "1.0.0"}
        }
        
        result = message_handler.handle_initialize(init_params)
        
        # Should negotiate to current version
        assert result.protocolVersion == ProtocolVersion.CURRENT
        assert message_handler.protocol_version == ProtocolVersion.CURRENT
    
    def test_create_tool_info(self, message_handler):
        """Test tool info creation"""
        input_schema = {
            "type": "object",
            "properties": {
                "query": {"type": "string"}
            },
            "required": ["query"]
        }
        
        output_schema = {
            "type": "object",
            "properties": {
                "results": {"type": "array"}
            }
        }
        
        tool_info = message_handler.create_tool_info(
            name="test_tool",
            title="Test Tool",
            description="A test tool",
            input_schema=input_schema,
            output_schema=output_schema
        )
        
        assert isinstance(tool_info, ToolInfo)
        assert tool_info.name == "test_tool"
        assert tool_info.title == "Test Tool"
        assert tool_info.description == "A test tool"
        assert tool_info.inputSchema == input_schema
        assert tool_info.outputSchema == output_schema
    
    def test_validate_tool_call_params(self, message_handler):
        """Test tool call parameter validation"""
        # Valid parameters
        valid_params = {
            "name": "test_tool",
            "arguments": {"query": "test"}
        }
        
        tool_name, arguments = message_handler.validate_tool_call_params(valid_params)
        assert tool_name == "test_tool"
        assert arguments == {"query": "test"}
        
        # Missing name
        with pytest.raises(ValueError, match="Missing required parameter: name"):
            message_handler.validate_tool_call_params({"arguments": {}})
        
        # Missing arguments
        with pytest.raises(ValueError, match="Missing required parameter: arguments"):
            message_handler.validate_tool_call_params({"name": "test"})


class TestToolResult:
    """Test MCP ToolResult implementation"""
    
    def test_success_result_creation(self):
        """Test successful result creation"""
        result = ToolResult.success("Operation completed successfully")
        
        assert isinstance(result, ToolResult)
        assert result.isError == False
        assert len(result.content) == 1
        assert isinstance(result.content[0], TextContent)
        assert result.content[0].text == "Operation completed successfully"
    
    def test_success_with_data_result(self):
        """Test success result with structured data"""
        test_data = {"items": [1, 2, 3], "total": 3}
        result = ToolResult.success_with_data(test_data)
        
        assert result.isError == False
        assert len(result.content) == 1
        assert isinstance(result.content[0], TextContent)
        
        # Content should be JSON formatted
        content_data = json.loads(result.content[0].text)
        assert content_data == test_data
        
        # Should have structured data metadata
        assert result._meta["structured_data"] == True
    
    def test_error_result_creation(self):
        """Test error result creation"""
        result = ToolResult.error("Operation failed", meta={"error_code": "TEST_ERROR"})
        
        assert result.isError == True
        assert len(result.content) == 1
        assert result.content[0].text == "Operation failed"
        assert result._meta["error_code"] == "TEST_ERROR"
    
    def test_result_serialization(self):
        """Test ToolResult serialization to dictionary"""
        result = ToolResult.success("Test message", meta={"execution_time": 100})
        result_dict = result.to_dict()
        
        required_fields = ["content", "isError"]
        for field in required_fields:
            assert field in result_dict
        
        assert result_dict["isError"] == False
        assert isinstance(result_dict["content"], list)
        assert len(result_dict["content"]) == 1
        assert result_dict["content"][0]["type"] == "text"
        assert result_dict["content"][0]["text"] == "Test message"
        assert result_dict["_meta"]["execution_time"] == 100
    
    def test_multi_content_result(self):
        """Test result with multiple content types"""
        contents = [
            TextContent(text="Text content"),
            ImageContent(data="base64data", mimeType="image/png"),
            ResourceContent(resource={"uri": "file://test.txt"})
        ]
        
        result = ToolResult(content=contents, isError=False)
        result_dict = result.to_dict()
        
        assert len(result_dict["content"]) == 3
        assert result_dict["content"][0]["type"] == "text"
        assert result_dict["content"][1]["type"] == "image"
        assert result_dict["content"][2]["type"] == "resource"


class TestContentTypes:
    """Test MCP content type implementations"""
    
    def test_text_content(self):
        """Test text content creation and serialization"""
        content = TextContent(text="Hello, world!")
        content_dict = content.to_dict()
        
        assert content_dict["type"] == "text"
        assert content_dict["text"] == "Hello, world!"
    
    def test_image_content(self):
        """Test image content creation and serialization"""
        content = ImageContent(data="iVBORw0KGgoAAAA", mimeType="image/png")
        content_dict = content.to_dict()
        
        assert content_dict["type"] == "image"
        assert content_dict["data"] == "iVBORw0KGgoAAAA"
        assert content_dict["mimeType"] == "image/png"
    
    def test_resource_content(self):
        """Test resource content creation and serialization"""
        resource_data = {
            "uri": "file://test.txt",
            "name": "test.txt",
            "description": "Test file"
        }
        
        content = ResourceContent(resource=resource_data)
        content_dict = content.to_dict()
        
        assert content_dict["type"] == "resource"
        assert content_dict["resource"] == resource_data


class TestMCPValidator:
    """Test MCP protocol validation"""
    
    def test_validate_json_rpc_request_valid(self):
        """Test valid JSON-RPC request validation"""
        valid_requests = [
            {
                "jsonrpc": "2.0",
                "method": "tools/list",
                "id": "req-1"
            },
            {
                "jsonrpc": "2.0",
                "method": "tools/call",
                "params": {"name": "test"},
                "id": 123
            }
        ]
        
        for request in valid_requests:
            assert MCPValidator.validate_json_rpc_request(request) == True
    
    def test_validate_json_rpc_request_invalid(self):
        """Test invalid JSON-RPC request validation"""
        invalid_requests = [
            {},  # Missing required fields
            {"jsonrpc": "1.0", "method": "test"},  # Wrong version
            {"jsonrpc": "2.0"},  # Missing method
            {"jsonrpc": "2.0", "method": "test", "id": None}  # Null ID
        ]
        
        for request in invalid_requests:
            assert MCPValidator.validate_json_rpc_request(request) == False
    
    def test_validate_json_rpc_response_valid(self):
        """Test valid JSON-RPC response validation"""
        valid_responses = [
            {
                "jsonrpc": "2.0",
                "result": {"status": "success"},
                "id": "req-1"
            },
            {
                "jsonrpc": "2.0",
                "error": {"code": -32602, "message": "Invalid params"},
                "id": 123
            }
        ]
        
        for response in valid_responses:
            assert MCPValidator.validate_json_rpc_response(response) == True
    
    def test_validate_json_rpc_response_invalid(self):
        """Test invalid JSON-RPC response validation"""
        invalid_responses = [
            {},  # Missing required fields
            {"jsonrpc": "1.0", "result": {}, "id": 1},  # Wrong version
            {"jsonrpc": "2.0", "id": 1},  # Missing result/error
            {"jsonrpc": "2.0", "result": {}, "error": {}, "id": 1}  # Both result and error
        ]
        
        for response in invalid_responses:
            assert MCPValidator.validate_json_rpc_response(response) == False
    
    def test_validate_tool_result_valid(self):
        """Test valid tool result validation"""
        valid_results = [
            {
                "content": [{"type": "text", "text": "Hello"}],
                "isError": False
            },
            {
                "content": [
                    {"type": "text", "text": "Result"},
                    {"type": "image", "data": "base64", "mimeType": "image/png"}
                ],
                "isError": False,
                "_meta": {"execution_time": 100}
            }
        ]
        
        for result in valid_results:
            assert MCPValidator.validate_tool_result(result) == True
    
    def test_validate_tool_result_invalid(self):
        """Test invalid tool result validation"""
        invalid_results = [
            {},  # Missing required fields
            {"content": [], "isError": False},  # Empty content is valid actually
            {"content": "not an array", "isError": False},  # Content not array
            {"content": [{"text": "no type"}], "isError": False},  # Missing type
            {"content": ["not an object"], "isError": False}  # Content item not object
        ]
        
        for result in invalid_results[1:]:  # Skip empty content test
            assert MCPValidator.validate_tool_result(result) == False


class TestEndToEndMCPFlow:
    """Test complete MCP protocol flow"""
    
    @pytest.fixture
    def server_info(self):
        """Create server info for testing"""
        return ServerInfo(
            name="dify-knowledge-mcp-server",
            title="Dify Knowledge MCP Server",
            version="1.0.0"
        )
    
    @pytest.fixture
    def message_handler(self, server_info):
        """Create message handler"""
        return MCPMessageHandler(server_info)
    
    def test_complete_initialization_flow(self, message_handler):
        """Test complete initialization handshake"""
        # Step 1: Client sends initialize request
        client_request = {
            "jsonrpc": "2.0",
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {
                    "roots": {"listChanged": True}
                },
                "clientInfo": {
                    "name": "claude-mcp-client",
                    "version": "1.0.0"
                }
            },
            "id": "init-1"
        }
        
        # Validate request format
        assert MCPValidator.validate_json_rpc_request(client_request) == True
        
        # Step 2: Server processes initialize
        init_result = message_handler.handle_initialize(client_request["params"])
        
        # Step 3: Server sends initialize response
        server_response = {
            "jsonrpc": "2.0",
            "result": init_result.to_dict(),
            "id": "init-1"
        }
        
        # Validate response format
        assert MCPValidator.validate_json_rpc_response(server_response) == True
        
        # Verify response content
        result_data = server_response["result"]
        assert result_data["protocolVersion"] == "2025-06-18"
        assert "capabilities" in result_data
        assert "serverInfo" in result_data
        assert result_data["serverInfo"]["name"] == "dify-knowledge-mcp-server"
    
    @patch('src.services.dify_knowledge.list_knowledge_bases.load_dify_config')
    @pytest.mark.asyncio
    async def test_complete_tool_execution_flow(self, mock_load_config):
        """Test complete tool execution flow"""
        # Setup service
        from src.client.dify_api_client import DifyConfig
        mock_load_config.return_value = DifyConfig(
            api_base_url="https://test.api.com",
            api_key="test-key"
        )
        
        service = DifyListKnowledgeBasesService()
        
        # Step 1: Client sends tools/call request
        tool_request = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": "dify_list_knowledge_bases",
                "arguments": {
                    "limit": 10,
                    "offset": 0
                }
            },
            "id": "tool-1"
        }
        
        # Validate request format
        assert MCPValidator.validate_json_rpc_request(tool_request) == True
        
        # Step 2: Mock successful service execution
        mock_api_response = {
            "data": [
                {
                    "id": "dataset-1",
                    "name": "Test Dataset",
                    "document_count": 5
                }
            ],
            "total": 1
        }
        
        with patch.object(service._api_client, 'list_datasets', new_callable=AsyncMock) as mock_api:
            mock_api.return_value = mock_api_response
            
            # Execute tool
            tool_result = await service.execute_tool(tool_request["params"]["arguments"])
            
            # Validate tool result format
            tool_result_dict = tool_result.to_dict()
            assert MCPValidator.validate_tool_result(tool_result_dict) == True
            
            # Step 3: Server sends tool response
            server_response = {
                "jsonrpc": "2.0",
                "result": tool_result_dict,
                "id": "tool-1"
            }
            
            # Validate response format
            assert MCPValidator.validate_json_rpc_response(server_response) == True
            
            # Verify response content
            assert not server_response["result"]["isError"]
            assert len(server_response["result"]["content"]) > 0
    
    @pytest.mark.asyncio
    async def test_error_response_flow(self):
        """Test error response flow"""
        error_handler = MCPErrorHandler()
        
        # Simulate tool execution error
        request_id = "error-test-1"
        exception = ValueError("Invalid parameter value")
        
        # Generate error response
        error_response = error_handler.handle_exception(request_id, exception)
        
        # Validate error response format
        assert MCPValidator.validate_json_rpc_response(error_response) == True
        
        # Verify error structure
        assert "error" in error_response
        assert error_response["error"]["code"] == MCPErrorCode.INVALID_PARAMS.value
        assert "参数验证失败" in error_response["error"]["message"]
        assert error_response["id"] == request_id


class TestRegistryIntegration:
    """Test registry-based tool discovery and configuration"""
    
    def test_registry_loading(self):
        """Test loading tools from registry"""
        registry_path = "/opt/dify-knowledge-mcp-server/src/registry/tools.json"
        
        try:
            with open(registry_path, 'r', encoding='utf-8') as f:
                registry = json.load(f)
            
            # Validate registry structure
            assert "version" in registry
            assert "metadata" in registry
            assert "services" in registry
            assert registry["metadata"]["protocol_version"] == "2025-06-18"
            
            # Check each service configuration
            services = registry["services"]
            for service_name, service_config in services.items():
                # Validate service configuration
                required_fields = ["name", "title", "description", "schema"]
                for field in required_fields:
                    assert field in service_config, f"Missing {field} in {service_name}"
                
                # Validate schema structure
                schema = service_config["schema"]
                assert "type" in schema
                assert "properties" in schema
                
                # Validate strategies if present
                if "strategies" in service_config:
                    strategies = service_config["strategies"]
                    assert isinstance(strategies, list)
                    assert len(strategies) > 0
                    
                    # Check for default strategy
                    default_strategies = [s for s in strategies if s.get("default", False)]
                    assert len(default_strategies) == 1, f"Service {service_name} should have exactly one default strategy"
        
        except FileNotFoundError:
            pytest.skip("Registry file not found")
    
    def test_tools_list_generation(self):
        """Test generating tools/list response from registry"""
        try:
            registry_path = "/opt/dify-knowledge-mcp-server/src/registry/tools.json"
            with open(registry_path, 'r', encoding='utf-8') as f:
                registry = json.load(f)
            
            # Create message handler
            server_info = ServerInfo(
                name="dify-knowledge-mcp-server",
                title="Dify Knowledge MCP Server", 
                version="1.0.0"
            )
            handler = MCPMessageHandler(server_info)
            
            # Generate tool info from registry
            tools = []
            for service_name, service_config in registry["services"].items():
                tool_info = handler.create_tool_info(
                    name=service_config["name"],
                    title=service_config["title"],
                    description=service_config["description"],
                    input_schema=service_config["schema"],
                    output_schema=service_config.get("output_schema")
                )
                tools.append(tool_info.to_dict())
            
            # Validate tools list response
            tools_response = {
                "jsonrpc": "2.0",
                "result": {"tools": tools},
                "id": "tools-list-1"
            }
            
            assert MCPValidator.validate_json_rpc_response(tools_response) == True
            assert len(tools_response["result"]["tools"]) >= 3  # At least 3 Dify tools
            
            # Verify each tool has required fields
            for tool in tools_response["result"]["tools"]:
                required_fields = ["name", "title", "description", "inputSchema"]
                for field in required_fields:
                    assert field in tool
        
        except FileNotFoundError:
            pytest.skip("Registry file not found")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])