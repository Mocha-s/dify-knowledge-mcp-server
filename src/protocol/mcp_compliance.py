"""
MCP 2025-06-18 协议合规性增强模块
确保严格遵循官方MCP规范的消息格式和生命周期管理
"""
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
import time
from datetime import datetime

class ProtocolVersion:
    """MCP协议版本管理"""
    V_2025_06_18 = "2025-06-18"
    CURRENT = "2025-06-18"
    SUPPORTED = ["2025-06-18", "2025-03-26", "2024-11-05"]
    
    @classmethod
    def is_supported(cls, version: str) -> bool:
        return version in cls.SUPPORTED
    
    @classmethod
    def negotiate_version(cls, client_version: str) -> str:
        """
        版本协商逻辑：
        - 如果客户端版本受支持，返回客户端版本
        - 否则返回服务器支持的最新版本
        """
        if cls.is_supported(client_version):
            return client_version
        return cls.CURRENT

@dataclass
class ServerInfo:
    """MCP服务器信息 - 严格按MCP规范"""
    name: str
    version: str
    protocol_version: str = "2025-06-18"
    
class ServerCapabilities:
    """MCP服务器能力声明 - 完整实现"""
    def __init__(self):
        self.logging = {}  # 支持日志
        self.prompts = {
            "listChanged": True  # 支持提示列表变更通知
        }
        self.resources = {
            "subscribe": True,   # 支持资源订阅
            "listChanged": True  # 支持资源列表变更通知
        }
        self.tools = {
            "listChanged": True  # 支持工具列表变更通知
        }
        
    def to_dict(self) -> Dict[str, Any]:
        return {
            "logging": self.logging,
            "prompts": self.prompts,
            "resources": self.resources,
            "tools": self.tools
        }

@dataclass
class InitializeRequest:
    """MCP初始化请求"""
    protocolVersion: str
    capabilities: Dict[str, Any]
    clientInfo: Dict[str, str]
    
    @classmethod
    def from_params(cls, params: Dict[str, Any]) -> 'InitializeRequest':
        return cls(
            protocolVersion=params.get("protocolVersion", "2025-06-18"),
            capabilities=params.get("capabilities", {}),
            clientInfo=params.get("clientInfo", {})
        )

@dataclass
class InitializeResult:
    """MCP初始化响应 - 标准格式"""
    protocolVersion: str
    capabilities: Dict[str, Any]
    serverInfo: Dict[str, str]
    instructions: Optional[str] = None  # 可选的客户端指令
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            "protocolVersion": self.protocolVersion,
            "capabilities": self.capabilities,
            "serverInfo": self.serverInfo
        }
        if self.instructions:
            result["instructions"] = self.instructions
        return result

@dataclass
class ToolInfo:
    """MCP工具信息 - 严格按规范格式"""
    name: str
    description: str
    inputSchema: Dict[str, Any]
    outputSchema: Optional[Dict[str, Any]] = None  # 可选输出schema
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.inputSchema
        }
        if self.outputSchema:
            result["outputSchema"] = self.outputSchema
        return result

class ContentType(Enum):
    """MCP内容类型"""
    TEXT = "text"
    IMAGE = "image"
    RESOURCE = "resource"

@dataclass 
class TextContent:
    """文本内容 - MCP标准格式"""
    type: str = "text"
    text: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {"type": self.type, "text": self.text}

@dataclass
class ImageContent:
    """图像内容 - MCP标准格式"""
    data: str  # base64编码
    mimeType: str
    type: str = "image"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "data": self.data,
            "mimeType": self.mimeType
        }

@dataclass
class ResourceContent:
    """资源内容 - MCP标准格式"""
    resource: Dict[str, Any]
    type: str = "resource"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "resource": self.resource
        }

@dataclass
class ToolResult:
    """
    MCP工具执行结果 - 严格按2025-06-18规范
    这是协议的核心返回格式
    """
    content: List[Union[TextContent, ImageContent, ResourceContent]]
    isError: bool = False
    _meta: Optional[Dict[str, Any]] = None
    
    @classmethod
    def success(cls, text: str = "", data: Any = None, meta: Optional[Dict[str, Any]] = None, **kwargs) -> 'ToolResult':
        """创建成功结果"""
        # 如果提供了data参数，优先使用data
        if data is not None:
            return cls.success_with_data(data, meta)
        
        # 兼容旧的参数名
        if 'tool_name' in kwargs:
            if not meta:
                meta = {}
            meta['tool_name'] = kwargs['tool_name']
        
        return cls(
            content=[TextContent(text=text)],
            isError=False,
            _meta=meta or {}
        )
    
    @classmethod
    def success_with_data(cls, data: Any, meta: Optional[Dict[str, Any]] = None) -> 'ToolResult':
        """创建包含结构化数据的成功结果"""
        import json
        text_data = json.dumps(data, ensure_ascii=False, indent=2) if isinstance(data, (dict, list)) else str(data)
        return cls(
            content=[TextContent(text=text_data)],
            isError=False,
            _meta=meta or {"structured_data": True}
        )
    
    @classmethod
    def error(cls, error_message: str, error_code: int = -32000, meta: Optional[Dict[str, Any]] = None, **kwargs) -> 'ToolResult':
        """创建错误结果"""
        # 兼容旧的参数名
        if not meta:
            meta = {}
        
        meta['error_code'] = error_code
        
        # 兼容工具名参数
        if 'tool_name' in kwargs:
            meta['tool_name'] = kwargs['tool_name']
        if 'execution_time_ms' in kwargs:
            meta['execution_time_ms'] = kwargs['execution_time_ms']
        
        return cls(
            content=[TextContent(text=error_message)],
            isError=True,
            _meta=meta
        )
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            "content": [content.to_dict() for content in self.content],
            "isError": self.isError
        }
        if self._meta:
            result["_meta"] = self._meta
        return result

class MCPMessageHandler:
    """MCP消息处理器 - 确保协议合规"""
    
    def __init__(self, server_info: ServerInfo):
        self.server_info = server_info
        self.capabilities = ServerCapabilities()
        self.session_id: Optional[str] = None
        self.protocol_version: str = ProtocolVersion.CURRENT
        
    def handle_initialize(self, params: Dict[str, Any]) -> InitializeResult:
        """
        处理initialize请求 - 严格按MCP规范
        """
        request = InitializeRequest.from_params(params)
        
        # 版本协商
        negotiated_version = ProtocolVersion.negotiate_version(request.protocolVersion)
        self.protocol_version = negotiated_version
        
        # 生成会话ID（可选）
        self.session_id = str(uuid.uuid4())
        
        return InitializeResult(
            protocolVersion=negotiated_version,
            capabilities=self.capabilities.to_dict(),
            serverInfo=asdict(self.server_info),
            instructions="MCP服务已就绪。请发送initialized通知完成握手。"
        )
    
    def create_tool_info(self, name: str, description: str, 
                        input_schema: Dict[str, Any], 
                        output_schema: Optional[Dict[str, Any]] = None) -> ToolInfo:
        """创建符合MCP规范的工具信息"""
        return ToolInfo(
            name=name,
            description=description,
            inputSchema=input_schema,
            outputSchema=output_schema
        )
    
    def validate_tool_call_params(self, params: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
        """
        验证tools/call参数格式
        返回: (tool_name, arguments)
        """
        if "name" not in params:
            raise ValueError("Missing required parameter: name")
        if "arguments" not in params:
            raise ValueError("Missing required parameter: arguments")
            
        return params["name"], params["arguments"]

class MCPValidator:
    """MCP协议验证器"""
    
    @staticmethod
    def validate_json_rpc_request(message: Dict[str, Any]) -> bool:
        """验证JSON-RPC 2.0请求格式"""
        required_fields = ["jsonrpc", "method"]
        
        # 检查必需字段
        for field in required_fields:
            if field not in message:
                return False
                
        # 检查JSON-RPC版本
        if message["jsonrpc"] != "2.0":
            return False
            
        # 请求必须有ID，且不能为null
        if "id" in message:
            if message["id"] is None:
                return False
        
        return True
    
    @staticmethod
    def validate_json_rpc_response(message: Dict[str, Any]) -> bool:
        """验证JSON-RPC 2.0响应格式"""
        required_fields = ["jsonrpc", "id"]
        
        # 检查必需字段
        for field in required_fields:
            if field not in message:
                return False
                
        # 检查JSON-RPC版本
        if message["jsonrpc"] != "2.0":
            return False
            
        # 必须有result或error之一，但不能同时有
        has_result = "result" in message
        has_error = "error" in message
        
        if not (has_result or has_error) or (has_result and has_error):
            return False
            
        return True
    
    @staticmethod
    def validate_tool_result(result: Dict[str, Any]) -> bool:
        """验证工具结果格式"""
        required_fields = ["content", "isError"]
        
        for field in required_fields:
            if field not in result:
                return False
                
        # content必须是数组
        if not isinstance(result["content"], list):
            return False
            
        # 验证content项格式
        for content_item in result["content"]:
            if not isinstance(content_item, dict):
                return False
            if "type" not in content_item:
                return False
                
        return True

# 使用示例和测试
if __name__ == "__main__":
    # 创建服务器信息
    server_info = ServerInfo(
        name="dify-knowledge-mcp-server",
        title="Dify Knowledge MCP Server",
        version="1.0.0"
    )
    
    # 创建消息处理器
    handler = MCPMessageHandler(server_info)
    
    # 测试初始化
    init_params = {
        "protocolVersion": "2025-06-18",
        "capabilities": {"roots": {"listChanged": True}},
        "clientInfo": {"name": "test-client", "version": "1.0.0"}
    }
    
    result = handler.handle_initialize(init_params)
    print("初始化结果:")
    print(result.to_dict())
    
    # 测试工具结果创建
    success_result = ToolResult.success("操作成功完成")
    error_result = ToolResult.error("操作失败: 参数无效")
    
    print("\n成功结果:")
    print(success_result.to_dict())
    
    print("\n错误结果:")
    print(error_result.to_dict())