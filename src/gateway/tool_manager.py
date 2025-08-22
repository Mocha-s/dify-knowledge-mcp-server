"""
Tool Manager (API Gateway) Implementation
实现 MCP 工具管理网关，负责服务发现、参数校验、熔断重试、调用路由
"""

import asyncio
import json
import logging
import time
from typing import Dict, Any, List, Optional, Type
from datetime import datetime, timedelta
from pathlib import Path
import importlib

from src.protocol.mcp_compliance import ToolResult
from src.protocol.error_handling import MCPErrorCode, mcp_error_handler
from src.services.base.service_enhanced import BaseService
from src.registry.registry_manager import RegistryManager


class CircuitBreaker:
    """
    熔断器实现
    """
    
    def __init__(self, failure_threshold: int = 5, reset_timeout: int = 60):
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.failure_count = 0
        self.last_failure_time: Optional[datetime] = None
        self.state = "closed"  # closed, open, half-open
    
    def can_execute(self) -> bool:
        """
        检查是否可以执行
        """
        if self.state == "closed":
            return True
        elif self.state == "open":
            if self.last_failure_time and (
                datetime.utcnow() - self.last_failure_time
            ) > timedelta(seconds=self.reset_timeout):
                self.state = "half-open"
                return True
            return False
        else:  # half-open
            return True
    
    def on_success(self):
        """
        记录成功执行
        """
        self.failure_count = 0
        self.state = "closed"
    
    def on_failure(self):
        """
        记录执行失败
        """
        self.failure_count += 1
        self.last_failure_time = datetime.utcnow()
        
        if self.failure_count >= self.failure_threshold:
            self.state = "open"


class ToolManager:
    """
    工具管理器 - MCP API 网关实现
    
    职责：
    - 基于注册表的服务发现和动态加载
    - 参数校验和依赖检查
    - 熔断、重试和超时管理
    - 工具调用路由和结果聚合
    - 健康检查和指标收集
    """
    
    def __init__(self, registry_path: str = "src/registry/tools.json", config: Optional[Dict[str, Any]] = None):
        self.logger = logging.getLogger(__name__)
        self.config = config or {}
        
        # 注册表管理器
        self.registry_manager = RegistryManager(registry_path)
        
        # 服务实例缓存
        self.service_instances: Dict[str, BaseService] = {}
        
        # 熔断器实例
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        
        # 性能指标
        self.metrics = {
            "total_calls": 0,
            "successful_calls": 0,
            "failed_calls": 0,
            "average_response_time": 0.0,
            "tool_metrics": {}
        }
        
        # 配置
        self.global_timeout = self.config.get("timeout_seconds", 30)
        self.max_retries = self.config.get("max_retries", 3)
        self.circuit_breaker_config = self.config.get("circuit_breaker", {
            "failure_threshold": 5,
            "reset_timeout_seconds": 60
        })
        
        self.logger.info("Tool Manager initialized")
    
    async def initialize(self):
        """
        初始化工具管理器
        """
        self.logger.info("Initializing Tool Manager...")
        
        # 加载注册表
        await self.registry_manager.load_registry()
        
        # 预加载服务实例
        await self._preload_services()
        
        self.logger.info(f"Tool Manager initialized with {len(self.service_instances)} services")
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """
        获取可用工具列表
        
        Returns:
            工具列表，符合 MCP 工具规范
        """
        tools = []
        registry_data = self.registry_manager.get_registry_data()
        
        for service_name, service_config in registry_data.get("services", {}).items():
            tool_info = {
                "name": service_name,
                "description": service_config.get("description", ""),
                "inputSchema": service_config.get("schema", {})
            }
            
            # 可选：输出 Schema
            if "output_schema" in service_config:
                tool_info["outputSchema"] = service_config["output_schema"]
            
            tools.append(tool_info)
        
        self.logger.debug(f"Listed {len(tools)} tools")
        return tools
    
    @mcp_error_handler
    async def execute_tool(self, tool_name: str, arguments: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolResult:
        """
        执行工具调用
        
        Args:
            tool_name: 工具名称
            arguments: 工具参数
            context: 执行上下文
            
        Returns:
            工具执行结果
        """
        start_time = time.time()
        context = context or {}
        
        try:
            self.metrics["total_calls"] += 1
            
            # 检查工具是否存在
            if tool_name not in self.service_instances:
                raise ValueError(f"Tool not found: {tool_name}")
            
            # 检查熔断器状态
            circuit_breaker = self._get_circuit_breaker(tool_name)
            if not circuit_breaker.can_execute():
                raise RuntimeError(f"Circuit breaker open for tool: {tool_name}")
            
            # 获取服务实例
            service = self.service_instances[tool_name]
            
            # 验证依赖
            await self._validate_dependencies(tool_name)
            
            # 参数校验
            self._validate_arguments(tool_name, arguments)
            
            # 执行工具（带重试）
            result = await self._execute_with_retry(service, arguments, context)
            
            # 记录成功
            circuit_breaker.on_success()
            self.metrics["successful_calls"] += 1
            
            # 更新指标
            execution_time = time.time() - start_time
            self._update_metrics(tool_name, execution_time, True)
            
            self.logger.info(f"Tool {tool_name} executed successfully in {execution_time:.3f}s")
            return result
            
        except Exception as e:
            # 记录失败
            circuit_breaker = self._get_circuit_breaker(tool_name)
            circuit_breaker.on_failure()
            self.metrics["failed_calls"] += 1
            
            execution_time = time.time() - start_time
            self._update_metrics(tool_name, execution_time, False)
            
            self.logger.error(f"Tool {tool_name} execution failed: {str(e)}", exc_info=True)
            
            # 返回错误结果
            return ToolResult.error(
                error_code=MCPErrorCode.TOOL_EXECUTION_ERROR.value,
                error_message=f"Tool execution failed: {str(e)}",
                tool_name=tool_name,
                execution_time_ms=int(execution_time * 1000)
            )
    
    async def _preload_services(self):
        """
        预加载服务实例
        """
        registry_data = self.registry_manager.get_registry_data()
        services = registry_data.get("services", {})
        
        for service_name, service_config in services.items():
            try:
                await self._load_service_instance(service_name, service_config)
            except Exception as e:
                self.logger.error(f"Failed to load service {service_name}: {str(e)}")
    
    async def _load_service_instance(self, service_name: str, service_config: Dict[str, Any]):
        """
        动态加载服务实例
        
        Args:
            service_name: 服务名称
            service_config: 服务配置
        """
        endpoint = service_config.get("endpoint")
        if not endpoint:
            raise ValueError(f"No endpoint defined for service: {service_name}")
        
        # 解析模块和类名
        if ":" not in endpoint:
            raise ValueError(f"Invalid endpoint format for service {service_name}: {endpoint}")
        
        module_path, class_name = endpoint.split(":", 1)
        
        try:
            # 动态导入模块
            module = importlib.import_module(module_path)
            service_class = getattr(module, class_name)
            
            # 检查是否继承自 BaseService
            if not issubclass(service_class, BaseService):
                raise TypeError(f"Service {service_name} must inherit from BaseService")
            
            # 创建服务实例
            service_instance = service_class()
            
            # 如果有配置方法，传入配置
            if hasattr(service_instance, 'configure'):
                service_instance.configure(self.config)
            
            self.service_instances[service_name] = service_instance
            
            self.logger.debug(f"Loaded service: {service_name} from {endpoint}")
            
        except Exception as e:
            self.logger.error(f"Failed to load service {service_name} from {endpoint}: {str(e)}")
            raise
    
    async def _validate_dependencies(self, tool_name: str):
        """
        验证工具依赖
        
        Args:
            tool_name: 工具名称
        """
        registry_data = self.registry_manager.get_registry_data()
        service_config = registry_data.get("services", {}).get(tool_name, {})
        dependencies = service_config.get("dependencies", [])
        
        for dependency in dependencies:
            if dependency not in self.service_instances:
                raise ValueError(f"Missing dependency for {tool_name}: {dependency}")
    
    def _validate_arguments(self, tool_name: str, arguments: Dict[str, Any]):
        """
        验证工具参数
        
        Args:
            tool_name: 工具名称
            arguments: 工具参数
        """
        registry_data = self.registry_manager.get_registry_data()
        service_config = registry_data.get("services", {}).get(tool_name, {})
        schema = service_config.get("schema", {})
        
        # 基础验证：检查必需参数
        required_fields = schema.get("required", [])
        for field in required_fields:
            if field not in arguments:
                raise ValueError(f"Missing required parameter for {tool_name}: {field}")
        
        # TODO: 集成 jsonschema 库进行完整验证
        # 当前实现简化验证，生产环境建议使用 jsonschema
        self.logger.debug(f"Arguments validated for {tool_name}")
    
    async def _execute_with_retry(self, service: BaseService, arguments: Dict[str, Any], context: Dict[str, Any]) -> ToolResult:
        """
        带重试机制的工具执行
        
        Args:
            service: 服务实例
            arguments: 工具参数
            context: 执行上下文
            
        Returns:
            工具执行结果
        """
        last_error = None
        
        for attempt in range(self.max_retries + 1):
            try:
                # 设置超时
                result = await asyncio.wait_for(
                    service.execute_tool(arguments, context),
                    timeout=self.global_timeout
                )
                return result
                
            except asyncio.TimeoutError:
                last_error = f"Tool execution timeout after {self.global_timeout}s"
                self.logger.warning(f"Attempt {attempt + 1} timeout")
                
            except Exception as e:
                last_error = str(e)
                self.logger.warning(f"Attempt {attempt + 1} failed: {last_error}")
                
                # 对于某些错误类型，不进行重试
                if self._is_non_retryable_error(e):
                    break
            
            # 退避等待（除了最后一次尝试）
            if attempt < self.max_retries:
                wait_time = min(2 ** attempt, 10)  # 指数退避，最大10秒
                await asyncio.sleep(wait_time)
        
        # 所有重试都失败
        raise RuntimeError(f"Tool execution failed after {self.max_retries + 1} attempts. Last error: {last_error}")
    
    def _is_non_retryable_error(self, error: Exception) -> bool:
        """
        判断是否为不可重试的错误
        
        Args:
            error: 异常对象
            
        Returns:
            是否为不可重试的错误
        """
        # 参数错误、认证错误等不应重试
        non_retryable_types = (ValueError, TypeError, KeyError)
        return isinstance(error, non_retryable_types)
    
    def _get_circuit_breaker(self, tool_name: str) -> CircuitBreaker:
        """
        获取工具的熔断器实例
        
        Args:
            tool_name: 工具名称
            
        Returns:
            熔断器实例
        """
        if tool_name not in self.circuit_breakers:
            self.circuit_breakers[tool_name] = CircuitBreaker(
                failure_threshold=self.circuit_breaker_config["failure_threshold"],
                reset_timeout=self.circuit_breaker_config["reset_timeout_seconds"]
            )
        return self.circuit_breakers[tool_name]
    
    def _update_metrics(self, tool_name: str, execution_time: float, success: bool):
        """
        更新性能指标
        
        Args:
            tool_name: 工具名称
            execution_time: 执行时间
            success: 是否成功
        """
        # 更新全局平均响应时间
        total_calls = self.metrics["total_calls"]
        current_avg = self.metrics["average_response_time"]
        self.metrics["average_response_time"] = (
            (current_avg * (total_calls - 1) + execution_time) / total_calls
        )
        
        # 更新工具级指标
        if tool_name not in self.metrics["tool_metrics"]:
            self.metrics["tool_metrics"][tool_name] = {
                "total_calls": 0,
                "successful_calls": 0,
                "failed_calls": 0,
                "average_response_time": 0.0,
                "last_called": None
            }
        
        tool_metrics = self.metrics["tool_metrics"][tool_name]
        tool_metrics["total_calls"] += 1
        tool_metrics["last_called"] = datetime.utcnow().isoformat()
        
        if success:
            tool_metrics["successful_calls"] += 1
        else:
            tool_metrics["failed_calls"] += 1
        
        # 更新工具平均响应时间
        tool_total = tool_metrics["total_calls"]
        tool_current_avg = tool_metrics["average_response_time"]
        tool_metrics["average_response_time"] = (
            (tool_current_avg * (tool_total - 1) + execution_time) / tool_total
        )
    
    async def health_check(self) -> Dict[str, Any]:
        """
        健康检查
        
        Returns:
            健康状态信息
        """
        status = {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "services": {},
            "circuit_breakers": {}
        }
        
        # 检查服务状态
        for service_name, service_instance in self.service_instances.items():
            try:
                # 如果服务有健康检查方法，调用它
                if hasattr(service_instance, 'health_check'):
                    service_health = await service_instance.health_check()
                    status["services"][service_name] = service_health
                else:
                    status["services"][service_name] = {"status": "unknown"}
            except Exception as e:
                status["services"][service_name] = {
                    "status": "unhealthy",
                    "error": str(e)
                }
        
        # 检查熔断器状态
        for tool_name, circuit_breaker in self.circuit_breakers.items():
            status["circuit_breakers"][tool_name] = {
                "state": circuit_breaker.state,
                "failure_count": circuit_breaker.failure_count,
                "last_failure": circuit_breaker.last_failure_time.isoformat() if circuit_breaker.last_failure_time else None
            }
        
        return status
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        获取性能指标
        
        Returns:
            性能指标数据
        """
        return {
            "timestamp": datetime.utcnow().isoformat(),
            **self.metrics
        }
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取管理器状态
        
        Returns:
            管理器状态信息
        """
        return {
            "loaded_services": list(self.service_instances.keys()),
            "circuit_breakers": {
                name: cb.state for name, cb in self.circuit_breakers.items()
            },
            "metrics": self.get_metrics(),
            "config": {
                "global_timeout": self.global_timeout,
                "max_retries": self.max_retries,
                "circuit_breaker": self.circuit_breaker_config
            }
        }
    
    async def shutdown(self):
        """
        优雅关闭管理器
        """
        self.logger.info("Shutting down Tool Manager...")
        
        # 关闭所有服务实例
        for service_name, service_instance in self.service_instances.items():
            try:
                if hasattr(service_instance, 'shutdown'):
                    await service_instance.shutdown()
            except Exception as e:
                self.logger.error(f"Error shutting down service {service_name}: {str(e)}")
        
        self.service_instances.clear()
        self.circuit_breakers.clear()
        
        self.logger.info("Tool Manager shutdown complete")