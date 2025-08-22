"""
MCP标准化错误处理体系
实现JSON-RPC错误码映射、错误分类和统一错误响应格式
"""
from typing import Dict, Any, Optional, Union
from dataclasses import dataclass
from enum import IntEnum
import logging
import traceback
from datetime import datetime

class MCPErrorCode(IntEnum):
    """MCP标准错误码 - 基于JSON-RPC 2.0和MCP规范"""
    
    # JSON-RPC 2.0 标准错误码
    PARSE_ERROR = -32700        # 解析错误 (无效JSON)
    INVALID_REQUEST = -32600    # 无效请求
    METHOD_NOT_FOUND = -32601   # 方法不存在
    INVALID_PARAMS = -32602     # 无效参数
    INTERNAL_ERROR = -32603     # 内部错误
    
    # MCP协议特定错误码
    RESOURCE_NOT_FOUND = -32002 # 资源不存在
    TOOL_EXECUTION_ERROR = -32000  # 工具执行错误
    
    # 应用层错误码 (-32099 到 -32000)
    AUTHENTICATION_ERROR = -32010   # 身份验证错误
    AUTHORIZATION_ERROR = -32011    # 授权错误
    RATE_LIMIT_ERROR = -32012       # 速率限制
    SERVICE_UNAVAILABLE = -32013    # 服务不可用
    VALIDATION_ERROR = -32014       # 数据验证错误
    DEPENDENCY_ERROR = -32015       # 依赖服务错误
    TIMEOUT_ERROR = -32016          # 超时错误
    CONFIGURATION_ERROR = -32017    # 配置错误

@dataclass
class MCPError:
    """MCP标准化错误对象"""
    code: int
    message: str
    data: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        error = {
            "code": self.code,
            "message": self.message
        }
        if self.data:
            error["data"] = self.data
        return error

class MCPErrorHandler:
    """MCP错误处理器 - 统一错误处理和响应生成"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
    
    def create_error_response(self, request_id: Union[str, int], 
                            error_code: MCPErrorCode, 
                            message: str,
                            details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """创建标准JSON-RPC错误响应"""
        error_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "request_id": request_id
        }
        if details:
            error_data.update(details)
            
        error = MCPError(
            code=error_code.value,
            message=message,
            data=error_data
        )
        
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": error.to_dict()
        }
    
    def handle_exception(self, request_id: Union[str, int], 
                        exception: Exception,
                        sensitive_mode: bool = True) -> Dict[str, Any]:
        """
        异常统一处理 - 根据异常类型映射到标准错误码
        """
        # 记录完整异常信息用于调试
        self.logger.error(f"Exception in request {request_id}: {str(exception)}")
        self.logger.debug(f"Traceback: {traceback.format_exc()}")
        
        # 根据异常类型映射错误码和消息
        error_mapping = self._get_error_mapping()
        exception_type = type(exception).__name__
        
        if exception_type in error_mapping:
            error_code, user_message = error_mapping[exception_type]
        else:
            error_code = MCPErrorCode.INTERNAL_ERROR
            user_message = "内部服务错误"
        
        # 敏感模式下隐藏技术细节
        if sensitive_mode:
            message = user_message
            details = {"error_type": exception_type}
        else:
            message = f"{user_message}: {str(exception)}"
            details = {
                "error_type": exception_type,
                "original_message": str(exception)
            }
        
        return self.create_error_response(request_id, error_code, message, details)
    
    def _get_error_mapping(self) -> Dict[str, tuple[MCPErrorCode, str]]:
        """异常类型到错误码的映射表"""
        return {
            "ValueError": (MCPErrorCode.INVALID_PARAMS, "参数验证失败"),
            "KeyError": (MCPErrorCode.INVALID_PARAMS, "缺少必需参数"),
            "TypeError": (MCPErrorCode.INVALID_PARAMS, "参数类型错误"),
            "FileNotFoundError": (MCPErrorCode.RESOURCE_NOT_FOUND, "资源不存在"),
            "PermissionError": (MCPErrorCode.AUTHORIZATION_ERROR, "访问权限不足"),
            "TimeoutError": (MCPErrorCode.TIMEOUT_ERROR, "请求超时"),
            "ConnectionError": (MCPErrorCode.SERVICE_UNAVAILABLE, "连接失败"),
            "ImportError": (MCPErrorCode.DEPENDENCY_ERROR, "依赖加载失败"),
            "ConfigurationError": (MCPErrorCode.CONFIGURATION_ERROR, "配置错误"),
            "AuthenticationError": (MCPErrorCode.AUTHENTICATION_ERROR, "身份验证失败"),
            "RateLimitError": (MCPErrorCode.RATE_LIMIT_ERROR, "请求频率超限")
        }

# 自定义异常类
class MCPException(Exception):
    """MCP基础异常类"""
    def __init__(self, message: str, error_code: MCPErrorCode = MCPErrorCode.INTERNAL_ERROR, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.error_code = error_code
        self.details = details or {}

class ConfigurationError(MCPException):
    """配置错误"""
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, MCPErrorCode.CONFIGURATION_ERROR, details)

class AuthenticationError(MCPException):
    """身份验证错误"""
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, MCPErrorCode.AUTHENTICATION_ERROR, details)

class RateLimitError(MCPException):
    """速率限制错误"""
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message, MCPErrorCode.RATE_LIMIT_ERROR, details)

class ToolExecutionError(MCPException):
    """工具执行错误"""
    def __init__(self, message: str, tool_name: str, details: Optional[Dict[str, Any]] = None):
        enhanced_details = {"tool_name": tool_name}
        if details:
            enhanced_details.update(details)
        super().__init__(message, MCPErrorCode.TOOL_EXECUTION_ERROR, enhanced_details)

# 错误处理装饰器
def mcp_error_handler(func=None, request_id_key: str = "id"):
    """MCP错误处理装饰器"""
    def decorator(func):
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                # 简化的错误处理，实际应用中应该有更完整的处理
                raise e
        
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                # 简化的错误处理，实际应用中应该有更完整的处理
                raise e
        
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper
    
    if func is None:
        return decorator
    else:
        return decorator(func)

# 使用示例
if __name__ == "__main__":
    import json
    
    # 创建错误处理器
    error_handler = MCPErrorHandler()
    
    # 测试各种错误场景
    test_cases = [
        (ValueError("参数无效"), "req_1"),
        (FileNotFoundError("文件不存在"), "req_2"),
        (ToolExecutionError("工具执行失败", "test_tool"), "req_3"),
        (Exception("未知错误"), "req_4")
    ]
    
    for exception, req_id in test_cases:
        error_response = error_handler.handle_exception(req_id, exception)
        print(f"\n{type(exception).__name__} 错误响应:")
        print(json.dumps(error_response, ensure_ascii=False, indent=2))