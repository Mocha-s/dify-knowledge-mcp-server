"""
MCP工具结果标准化和BaseService增强
集成协议合规性和错误处理，提供统一的服务基类
"""
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import asyncio
import time
import json
import logging
from enum import Enum

from src.protocol.mcp_compliance import ToolResult, TextContent, ImageContent, ResourceContent
from src.protocol.error_handling import MCPErrorHandler, MCPErrorCode, ToolExecutionError, ConfigurationError, MCPException

class ServiceStatus(Enum):
    """服务执行状态"""
    SUCCESS = "success"
    ERROR = "error" 
    PARTIAL = "partial"
    TIMEOUT = "timeout"

@dataclass
class ServiceResponse:
    """服务响应 - 内部使用格式"""
    status: ServiceStatus
    message: str
    data: Optional[Any] = None
    execution_time_ms: Optional[int] = None
    strategy_used: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def success(cls, data: Any, message: str = "执行成功", 
                strategy: Optional[str] = None, 
                execution_time: Optional[int] = None) -> 'ServiceResponse':
        return cls(
            status=ServiceStatus.SUCCESS,
            message=message,
            data=data,
            execution_time_ms=execution_time,
            strategy_used=strategy
        )
    
    @classmethod
    def error(cls, message: str, data: Optional[Any] = None,
              strategy: Optional[str] = None) -> 'ServiceResponse':
        return cls(
            status=ServiceStatus.ERROR,
            message=message,
            data=data,
            strategy_used=strategy
        )

class BaseStrategy(ABC):
    """策略基类 - 实现SOLID的策略模式"""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.logger = logging.getLogger(f"strategy.{name}")
    
    @abstractmethod
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        """执行策略逻辑"""
        pass
    
    async def validate_arguments(self, arguments: Dict[str, Any], schema: Dict[str, Any]) -> bool:
        """参数验证 - 可被子类覆盖"""
        # 基础验证逻辑，子类可扩展
        return True

class BaseService(ABC):
    """
    MCP服务基类 - 标准化工具结果输出
    实现SOLID原则的可扩展服务架构
    """
    
    def __init__(self, service_name: str, config: Dict[str, Any]):
        self.service_name = service_name
        self.config = config
        self.strategies: Dict[str, BaseStrategy] = {}
        self.error_handler = MCPErrorHandler()
        self.logger = logging.getLogger(f"service.{service_name}")
        
        # 初始化策略
        self._initialize_strategies()
        
        # 设置默认策略
        self._set_default_strategy()
    
    @abstractmethod
    def _initialize_strategies(self) -> None:
        """初始化可用策略 - 子类必须实现"""
        pass
    
    def register_strategy(self, strategy: BaseStrategy) -> None:
        """注册策略"""
        self.strategies[strategy.name] = strategy
        self.logger.info(f"已注册策略: {strategy.name}")
    
    def _set_default_strategy(self) -> None:
        """设置默认策略"""
        default_strategies = [s for s in self.strategies.values() 
                            if hasattr(self.config.get('strategies', [{}])[0], 'default') 
                            and self.config.get('strategies', [{}])[0].get('default')]
        
        if default_strategies:
            self.default_strategy = default_strategies[0].name
        elif self.strategies:
            self.default_strategy = list(self.strategies.keys())[0]
        else:
            raise ConfigurationError(f"服务 {self.service_name} 未配置任何策略")
    
    async def execute_tool(self, arguments: Dict[str, Any], 
                          strategy_name: Optional[str] = None) -> ToolResult:
        """
        执行工具调用 - 返回标准MCP ToolResult格式
        这是外部调用的统一入口
        """
        start_time = time.time()
        
        try:
            # 选择策略
            strategy = self._get_strategy(strategy_name)
            
            # 参数验证
            await self._validate_arguments(arguments)
            
            # 构建执行上下文
            context = self._build_context(arguments, strategy.name)
            
            # 执行策略
            service_response = await strategy.execute(arguments, context)
            
            # 计算执行时间
            execution_time = int((time.time() - start_time) * 1000)
            service_response.execution_time_ms = execution_time
            
            # 转换为MCP标准格式
            return self._service_response_to_tool_result(service_response)
            
        except Exception as e:
            self.logger.error(f"工具执行失败: {str(e)}")
            return self._handle_execution_error(e, strategy_name)
    
    def _get_strategy(self, strategy_name: Optional[str]) -> BaseStrategy:
        """获取策略实例"""
        name = strategy_name or self.default_strategy
        
        if name not in self.strategies:
            available = list(self.strategies.keys())
            raise ValueError(f"策略 '{name}' 不存在。可用策略: {available}")
        
        return self.strategies[name]
    
    async def _validate_arguments(self, arguments: Dict[str, Any]) -> None:
        """参数验证 - 基于注册表schema"""
        schema = self.config.get('schema', {})
        
        # 检查必需参数
        required = schema.get('required', [])
        for param in required:
            if param not in arguments:
                raise ValueError(f"缺少必需参数: {param}")
        
        # 类型验证（简化版本，生产环境建议使用jsonschema）
        properties = schema.get('properties', {})
        for param, value in arguments.items():
            if param in properties:
                expected_type = properties[param].get('type')
                if not self._validate_type(value, expected_type):
                    raise TypeError(f"参数 '{param}' 类型错误，期望: {expected_type}")
    
    def _validate_type(self, value: Any, expected_type: str) -> bool:
        """简单类型验证"""
        type_mapping = {
            "string": str,
            "number": (int, float),
            "integer": int,
            "boolean": bool,
            "object": dict,
            "array": list
        }
        
        if expected_type not in type_mapping:
            return True  # 未知类型跳过验证
            
        expected_python_type = type_mapping[expected_type]
        return isinstance(value, expected_python_type)
    
    def _build_context(self, arguments: Dict[str, Any], strategy_name: str) -> Dict[str, Any]:
        """构建执行上下文"""
        return {
            "service_name": self.service_name,
            "strategy": strategy_name,
            "timestamp": time.time(),
            "request_id": arguments.get("_request_id", "unknown")
        }
    
    def _service_response_to_tool_result(self, response: ServiceResponse) -> ToolResult:
        """
        ServiceResponse转换为MCP标准ToolResult
        应用output_schema过滤（如果配置了严格模式）
        """
        if response.status == ServiceStatus.ERROR:
            return ToolResult.error(response.message, meta={
                "execution_time_ms": response.execution_time_ms,
                "strategy_used": response.strategy_used
            })
        
        # 应用输出过滤
        filtered_data = self._apply_output_filter(response.data)
        
        # 构建meta信息
        meta = {
            "status": response.status.value,
            "execution_time_ms": response.execution_time_ms,
            "strategy_used": response.strategy_used
        }
        meta.update(response.metadata)
        
        return ToolResult.success_with_data(filtered_data, meta)
    
    def _apply_output_filter(self, data: Any) -> Any:
        """
        应用output_schema过滤 - 实现DRY原则
        仅在strict模式下过滤，否则返回完整数据
        """
        strict_mode = self.config.get('strict_schema', True)
        output_schema = self.config.get('output_schema')
        
        if not strict_mode or not output_schema or not isinstance(data, dict):
            return data
        
        # 基于output_schema过滤字段
        properties = output_schema.get('properties', {})
        filtered = {}
        
        for key in properties.keys():
            if key in data:
                filtered[key] = data[key]
        
        return filtered
    
    def _handle_execution_error(self, exception: Exception, strategy_name: Optional[str]) -> ToolResult:
        """处理执行异常"""
        if isinstance(exception, MCPException):
            return ToolResult.error(str(exception), meta={
                "error_code": exception.error_code.name,
                "strategy_used": strategy_name,
                "details": exception.details
            })
        
        # 包装为工具执行错误
        tool_error = ToolExecutionError(
            f"工具执行异常: {str(exception)}", 
            self.service_name,
            {"original_exception": type(exception).__name__}
        )
        
        return ToolResult.error(str(tool_error), meta={
            "error_code": tool_error.error_code.name,
            "strategy_used": strategy_name
        })

# 工具结果构建器 - 便于复杂结果构造
class ToolResultBuilder:
    """MCP工具结果构建器 - 支持多种内容类型"""
    
    def __init__(self):
        self.contents: List[Union[TextContent, ImageContent, ResourceContent]] = []
        self.is_error = False
        self.meta: Dict[str, Any] = {}
    
    def add_text(self, text: str) -> 'ToolResultBuilder':
        """添加文本内容"""
        self.contents.append(TextContent(text=text))
        return self
    
    def add_image(self, data: str, mime_type: str) -> 'ToolResultBuilder':
        """添加图像内容"""
        self.contents.append(ImageContent(data=data, mimeType=mime_type))
        return self
    
    def add_resource(self, resource: Dict[str, Any]) -> 'ToolResultBuilder':
        """添加资源内容"""
        self.contents.append(ResourceContent(resource=resource))
        return self
    
    def add_json_data(self, data: Any) -> 'ToolResultBuilder':
        """添加JSON格式数据"""
        json_text = json.dumps(data, ensure_ascii=False, indent=2)
        self.contents.append(TextContent(text=json_text))
        return self
    
    def set_error(self, is_error: bool = True) -> 'ToolResultBuilder':
        """设置错误状态"""
        self.is_error = is_error
        return self
    
    def set_meta(self, **meta_data) -> 'ToolResultBuilder':
        """设置元数据"""
        self.meta.update(meta_data)
        return self
    
    def build(self) -> ToolResult:
        """构建最终结果"""
        return ToolResult(
            content=self.contents,
            isError=self.is_error,
            _meta=self.meta if self.meta else None
        )

# 使用示例
if __name__ == "__main__":
    # 示例1: 简单文本结果
    simple_result = ToolResult.success("查询完成，找到3条记录")
    print("简单结果:", json.dumps(simple_result.to_dict(), ensure_ascii=False, indent=2))
    
    # 示例2: 复杂多内容结果
    complex_result = (ToolResultBuilder()
                     .add_text("查询结果:")
                     .add_json_data({"total": 3, "items": ["item1", "item2", "item3"]})
                     .set_meta(execution_time_ms=150, cache_hit=True)
                     .build())
    
    print("\n复杂结果:", json.dumps(complex_result.to_dict(), ensure_ascii=False, indent=2))
    
    # 示例3: 错误结果
    error_result = ToolResult.error("查询失败: 数据库连接超时", meta={
        "error_code": "DATABASE_TIMEOUT",
        "retry_after": 30
    })
    print("\n错误结果:", json.dumps(error_result.to_dict(), ensure_ascii=False, indent=2))