"""
MCP Server Core Implementation
实现 MCP 2025-06-18 协议服务器核心，处理协议协商、工具注册和调用路由
"""

import json
import logging
from typing import Dict, Any, List, Optional, Union
from datetime import datetime

from src.protocol.mcp_compliance import (
    ProtocolVersion, ServerInfo, ServerCapabilities, ToolResult
)
from src.protocol.error_handling import MCPErrorCode, mcp_error_handler
from src.gateway.tool_manager import ToolManager


class MCPServer:
    """
    MCP 2025-06-18 协议服务器核心实现
    
    职责：
    - 协议版本协商和初始化
    - 工具列表管理和暴露
    - 工具调用路由到网关
    - JSON-RPC 消息处理
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.logger = logging.getLogger(__name__)
        self.config = config or {}
        
        # 协议版本管理
        self.supported_versions = [
            ProtocolVersion.V_2025_06_18,
            "2025-06-18",  # 字符串形式兼容
            "2025-03-26",  # 向后兼容
            "2024-11-05",  # 向后兼容
            "1.0.0"  # 向后兼容
        ]
        self.negotiated_version: Optional[str] = None
        
        # 服务器信息
        self.server_info = ServerInfo(
            name=self.config.get("server_name", "Dify Knowledge MCP Server"),
            version=self.config.get("server_version", "1.0.0"),
            protocol_version=ProtocolVersion.V_2025_06_18
        )
        
        # 服务器能力
        self.capabilities = ServerCapabilities()
        # 修改能力设置（如果需要禁用某些功能）
        if not self.config.get("enable_prompts", False):
            self.capabilities.prompts = {}
        if not self.config.get("enable_resources", False):
            self.capabilities.resources = {}
        
        # 工具管理器
        self.tool_manager = ToolManager(
            registry_path=self.config.get("registry_path", "src/registry/tools.json"),
            config=self.config
        )
        
        # 初始化状态
        self.initialized = False
        self.session_data: Dict[str, Any] = {}
        
        self.logger.info(f"MCP Server initialized: {self.server_info.name} v{self.server_info.version}")
    
    @mcp_error_handler
    async def handle_jsonrpc_request(self, session_id: str, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        处理 JSON-RPC 2.0 请求
        
        Args:
            session_id: 会话标识符
            request: JSON-RPC 请求对象
            
        Returns:
            JSON-RPC 响应对象，如果是keepalive消息则返回None
        """
        # 检查是否为keepalive消息
        if isinstance(request, dict) and request.get("type") == "keepalive":
            # keepalive消息不需要处理，直接返回None（不发送响应）
            self.logger.debug(f"Received keepalive message for session {session_id}")
            return None
        
        # 检查是否为JSON-RPC响应（包含result或error字段，不是请求）
        if isinstance(request, dict) and ("result" in request or "error" in request):
            # 这是响应消息，不是请求，不应该被处理
            self.logger.debug(f"Received JSON-RPC response (not request) for session {session_id}, ignoring")
            return None
            
        # 验证 JSON-RPC 请求格式
        if not self._validate_jsonrpc_request(request):
            return self._create_error_response(
                request.get("id"),
                MCPErrorCode.INVALID_REQUEST,
                "Invalid JSON-RPC 2.0 request format"
            )
        
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")
        
        self.logger.debug(f"Handling JSON-RPC method: {method} for session: {session_id}")
        
        try:
            # 路由到相应的处理方法
            if method == "initialize":
                result = await self.handle_initialize(params)
            elif method == "tools/list":
                result = await self.handle_tools_list(params)
            elif method == "tools/call":
                result = await self.handle_tools_call(params)
            elif method == "ping":
                result = await self.handle_ping(params)
            elif method.startswith("notifications/"):
                # 处理通知消息（如 notifications/initialized）
                self.logger.debug(f"Received notification: {method}")
                
                # 特殊处理 notifications/initialized
                if method == "notifications/initialized":
                    self.initialized = True
                    self.logger.info(f"Client initialized - ready for operations (session: {session_id})")
                
                # 通知消息不需要响应
                return None
            else:
                return self._create_error_response(
                    request_id,
                    MCPErrorCode.METHOD_NOT_FOUND,
                    f"Method not found: {method}"
                )
            
            return self._create_success_response(request_id, result)
            
        except Exception as e:
            self.logger.error(f"Error handling {method}: {str(e)}", exc_info=True)
            return self._create_error_response(
                request_id,
                MCPErrorCode.INTERNAL_ERROR,
                "Internal server error"
            )
    
    @mcp_error_handler
    async def handle_initialize(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理初始化请求 - MCP 协议协商
        
        Args:
            params: 初始化参数
            
        Returns:
            初始化响应
        """
        client_version = params.get("protocolVersion")
        client_capabilities = params.get("capabilities", {})
        client_info = params.get("clientInfo", {})
        
        # 协议版本协商
        if client_version not in self.supported_versions:
            self.logger.warning(f"Unsupported client protocol version: {client_version}")
            # 仍然尝试协商，使用最新支持的版本
            self.negotiated_version = ProtocolVersion.V_2025_06_18
        else:
            self.negotiated_version = client_version
        
        self.logger.info(f"Protocol negotiated: {self.negotiated_version}")
        self.logger.info(f"Client info: {client_info}")
        
        # 初始化工具管理器
        await self.tool_manager.initialize()
        
        # 标记已初始化
        self.initialized = True
        
        # 保存会话信息
        self.session_data.update({
            "client_version": client_version,
            "client_capabilities": client_capabilities,
            "client_info": client_info,
            "initialized_at": datetime.utcnow().isoformat()
        })
        
        return {
            "protocolVersion": self.negotiated_version,
            "serverInfo": {
                "name": self.server_info.name,
                "version": self.server_info.version
            },
            "capabilities": self.capabilities.to_dict()
        }
    
    @mcp_error_handler
    async def handle_tools_list(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理工具列表请求
        
        Args:
            params: 请求参数
            
        Returns:
            工具列表响应
        """
        if not self.initialized:
            raise ValueError("Server not initialized. Call initialize first.")
        
        # 获取可用工具列表
        tools = await self.tool_manager.list_tools()
        
        self.logger.info(f"Listed {len(tools)} available tools")
        
        return {
            "tools": tools
        }
    
    @mcp_error_handler
    async def handle_tools_call(self, params: Dict[str, Any]) -> ToolResult:
        """
        处理工具调用请求
        
        Args:
            params: 工具调用参数
            
        Returns:
            工具执行结果
        """
        if not self.initialized:
            raise ValueError("Server not initialized. Call initialize first.")
        
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        
        if not tool_name:
            raise ValueError("Tool name is required")
        
        self.logger.info(f"Calling tool: {tool_name}")
        self.logger.debug(f"Tool arguments: {arguments}")
        
        # 通过网关执行工具
        result = await self.tool_manager.execute_tool(tool_name, arguments)
        
        self.logger.info(f"Tool {tool_name} executed successfully")
        return result
    
    @mcp_error_handler
    async def handle_ping(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理心跳请求
        
        Args:
            params: 心跳参数
            
        Returns:
            心跳响应
        """
        return {
            "status": "ok",
            "timestamp": datetime.utcnow().isoformat(),
            "server": self.server_info.name,
            "version": self.server_info.version,
            "initialized": self.initialized
        }
    
    def _validate_jsonrpc_request(self, request: Dict[str, Any]) -> bool:
        """
        验证 JSON-RPC 2.0 请求格式
        
        Args:
            request: 请求对象
            
        Returns:
            是否为有效的 JSON-RPC 请求
        """
        if not isinstance(request, dict):
            return False
        
        # 必须字段检查
        if request.get("jsonrpc") != "2.0":
            return False
        
        if "method" not in request:
            return False
        
        method = request.get("method")
        if not isinstance(method, str) or not method:
            return False
        
        # id 字段可选，但如果存在必须是字符串、数字或 null
        if "id" in request:
            request_id = request.get("id")
            if not (isinstance(request_id, (str, int, type(None)))):
                return False
        
        return True
    
    def _create_success_response(self, request_id: Any, result: Any) -> Dict[str, Any]:
        """
        创建成功响应
        
        Args:
            request_id: 请求ID
            result: 结果数据
            
        Returns:
            JSON-RPC 成功响应
        """
        # 如果结果是 ToolResult 对象，转换为字典
        if hasattr(result, 'to_dict'):
            result = result.to_dict()
        
        response = {
            "jsonrpc": "2.0",
            "result": result
        }
        
        # 只有在请求包含 id 时才返回 id
        if request_id is not None:
            response["id"] = request_id
        
        return response
    
    def _create_error_response(self, request_id: Any, error_code: MCPErrorCode, message: str, data: Any = None) -> Dict[str, Any]:
        """
        创建错误响应
        
        Args:
            request_id: 请求ID
            error_code: 错误代码
            message: 错误消息
            data: 额外错误数据
            
        Returns:
            JSON-RPC 错误响应
        """
        error = {
            "code": error_code.value,
            "message": message
        }
        
        if data is not None:
            error["data"] = data
        
        response = {
            "jsonrpc": "2.0",
            "error": error
        }
        
        # 只有在请求包含 id 时才返回 id
        if request_id is not None:
            response["id"] = request_id
        
        return response
    
    async def shutdown(self):
        """
        优雅关闭服务器
        """
        self.logger.info("Shutting down MCP server...")
        
        if hasattr(self.tool_manager, 'shutdown'):
            await self.tool_manager.shutdown()
        
        self.initialized = False
        self.session_data.clear()
        
        self.logger.info("MCP server shutdown complete")
    
    def get_server_status(self) -> Dict[str, Any]:
        """
        获取服务器状态信息
        
        Returns:
            服务器状态
        """
        return {
            "server_info": {
                "name": self.server_info.name,
                "version": self.server_info.version,
                "protocol_version": self.server_info.protocol_version
            },
            "capabilities": {
                "tools": self.capabilities.tools,
                "logging": self.capabilities.logging,
                "prompts": self.capabilities.prompts,
                "resources": self.capabilities.resources
            },
            "runtime": {
                "initialized": self.initialized,
                "negotiated_version": self.negotiated_version,
                "session_data": self.session_data
            },
            "tools": self.tool_manager.get_status() if hasattr(self.tool_manager, 'get_status') else {}
        }