"""
Registry Manager Implementation
实现注册表管理器，负责动态加载、校验和管理服务注册表
"""

import json
import logging
import os
from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime
import jsonschema


class RegistryManager:
    """
    注册表管理器
    
    职责：
    - 加载和解析 tools.json 注册表
    - 验证注册表格式和服务配置
    - 支持环境变量覆盖和动态重载
    - 提供服务发现和配置查询接口
    """
    
    def __init__(self, registry_path: str):
        self.logger = logging.getLogger(__name__)
        self.registry_path = Path(registry_path)
        self.registry_data: Dict[str, Any] = {}
        self.last_modified: Optional[datetime] = None
        
        # 注册表 Schema 定义
        self.registry_schema = {
            "type": "object",
            "required": ["version", "services"],
            "properties": {
                "version": {"type": "string"},
                "metadata": {
                    "type": "object",
                    "properties": {
                        "protocol_version": {"type": "string"},
                        "description": {"type": "string"}
                    }
                },
                "services": {
                    "type": "object",
                    "patternProperties": {
                        "^[a-zA-Z][a-zA-Z0-9_]*$": {
                            "type": "object",
                            "required": ["name", "title", "description", "endpoint"],
                            "properties": {
                                "name": {"type": "string"},
                                "title": {"type": "string"},
                                "description": {"type": "string"},
                                "version": {"type": "string"},
                                "category": {
                                    "type": "string",
                                    "enum": ["memory", "aggregated", "specialized", "integration"]
                                },
                                "endpoint": {"type": "string"},
                                "strategies": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "required": ["name", "description"],
                                        "properties": {
                                            "name": {"type": "string"},
                                            "description": {"type": "string"},
                                            "default": {"type": "boolean"}
                                        }
                                    }
                                },
                                "schema": {"type": "object"},
                                "output_schema": {"type": "object"},
                                "dependencies": {
                                    "type": "array",
                                    "items": {"type": "string"}
                                },
                                "health_check": {"type": "string"},
                                "metrics": {"type": "string"},
                                "enabled": {"type": "boolean"}
                            }
                        }
                    }
                },
                "global_config": {
                    "type": "object",
                    "properties": {
                        "timeout_seconds": {"type": "number"},
                        "max_retries": {"type": "integer"},
                        "circuit_breaker": {
                            "type": "object",
                            "properties": {
                                "failure_threshold": {"type": "integer"},
                                "reset_timeout_seconds": {"type": "integer"}
                            }
                        }
                    }
                }
            }
        }
        
        self.logger.info(f"Registry Manager initialized with path: {self.registry_path}")
    
    async def load_registry(self, force_reload: bool = False) -> Dict[str, Any]:
        """
        加载注册表文件
        
        Args:
            force_reload: 是否强制重新加载
            
        Returns:
            注册表数据
        """
        if not self.registry_path.exists():
            raise FileNotFoundError(f"Registry file not found: {self.registry_path}")
        
        # 检查文件修改时间
        current_modified = datetime.fromtimestamp(self.registry_path.stat().st_mtime)
        
        if not force_reload and self.last_modified and current_modified <= self.last_modified:
            self.logger.debug("Registry file not modified, using cached data")
            return self.registry_data
        
        self.logger.info(f"Loading registry from: {self.registry_path}")
        
        try:
            with open(self.registry_path, 'r', encoding='utf-8') as f:
                raw_data = json.load(f)
            
            # 应用环境变量覆盖
            processed_data = await self._apply_environment_overrides(raw_data)
            
            # 验证注册表格式
            self._validate_registry(processed_data)
            
            # 过滤禁用的服务
            filtered_data = self._filter_enabled_services(processed_data)
            
            # 验证服务依赖
            self._validate_dependencies(filtered_data)
            
            self.registry_data = filtered_data
            self.last_modified = current_modified
            
            self.logger.info(f"Registry loaded successfully with {len(self.registry_data.get('services', {}))} services")
            
            return self.registry_data
            
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in registry file: {str(e)}")
        except Exception as e:
            self.logger.error(f"Failed to load registry: {str(e)}")
            raise
    
    async def _apply_environment_overrides(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        应用环境变量覆盖
        
        Args:
            data: 原始注册表数据
            
        Returns:
            应用覆盖后的数据
        """
        # 复制数据以避免修改原始数据
        result = json.loads(json.dumps(data))
        
        # 全局配置覆盖
        if "global_config" in result:
            global_config = result["global_config"]
            
            # 超时配置
            if timeout_env := os.getenv("MCP_GLOBAL_TIMEOUT"):
                try:
                    global_config["timeout_seconds"] = float(timeout_env)
                    self.logger.debug(f"Override global timeout: {timeout_env}")
                except ValueError:
                    self.logger.warning(f"Invalid timeout value in MCP_GLOBAL_TIMEOUT: {timeout_env}")
            
            # 重试配置
            if retries_env := os.getenv("MCP_MAX_RETRIES"):
                try:
                    global_config["max_retries"] = int(retries_env)
                    self.logger.debug(f"Override max retries: {retries_env}")
                except ValueError:
                    self.logger.warning(f"Invalid retries value in MCP_MAX_RETRIES: {retries_env}")
        
        # 服务级配置覆盖
        services = result.get("services", {})
        for service_name, service_config in services.items():
            # 启用/禁用服务
            env_key = f"MCP_SERVICE_{service_name.upper()}_ENABLED"
            if enabled_env := os.getenv(env_key):
                service_config["enabled"] = enabled_env.lower() in ("true", "1", "yes", "on")
                self.logger.debug(f"Override {service_name} enabled: {service_config['enabled']}")
        
        return result
    
    def _validate_registry(self, data: Dict[str, Any]):
        """
        验证注册表格式
        
        Args:
            data: 注册表数据
        """
        try:
            jsonschema.validate(data, self.registry_schema)
            self.logger.debug("Registry schema validation passed")
        except jsonschema.ValidationError as e:
            raise ValueError(f"Registry validation failed: {e.message}")
        except Exception as e:
            # 如果 jsonschema 不可用，进行基础验证
            self.logger.warning(f"Advanced validation failed, falling back to basic validation: {str(e)}")
            self._basic_validation(data)
    
    def _basic_validation(self, data: Dict[str, Any]):
        """
        基础验证（当 jsonschema 不可用时）
        
        Args:
            data: 注册表数据
        """
        if not isinstance(data, dict):
            raise ValueError("Registry must be a JSON object")
        
        if "version" not in data:
            raise ValueError("Registry must have a version field")
        
        if "services" not in data:
            raise ValueError("Registry must have a services field")
        
        if not isinstance(data["services"], dict):
            raise ValueError("Services must be a JSON object")
        
        # 验证每个服务配置
        for service_name, service_config in data["services"].items():
            if not isinstance(service_config, dict):
                raise ValueError(f"Service {service_name} configuration must be a JSON object")
            
            required_fields = ["name", "title", "description", "endpoint"]
            for field in required_fields:
                if field not in service_config:
                    raise ValueError(f"Service {service_name} missing required field: {field}")
    
    def _filter_enabled_services(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        过滤已启用的服务
        
        Args:
            data: 注册表数据
            
        Returns:
            过滤后的数据
        """
        result = json.loads(json.dumps(data))
        services = result.get("services", {})
        
        # 过滤禁用的服务
        enabled_services = {}
        for service_name, service_config in services.items():
            if service_config.get("enabled", True):  # 默认启用
                enabled_services[service_name] = service_config
            else:
                self.logger.info(f"Service {service_name} is disabled, skipping")
        
        result["services"] = enabled_services
        return result
    
    def _validate_dependencies(self, data: Dict[str, Any]):
        """
        验证服务依赖关系
        
        Args:
            data: 注册表数据
        """
        services = data.get("services", {})
        service_names = set(services.keys())
        
        for service_name, service_config in services.items():
            dependencies = service_config.get("dependencies", [])
            
            for dependency in dependencies:
                if dependency not in service_names:
                    raise ValueError(f"Service {service_name} has missing dependency: {dependency}")
        
        self.logger.debug("Dependency validation passed")
    
    def get_registry_data(self) -> Dict[str, Any]:
        """
        获取注册表数据
        
        Returns:
            注册表数据
        """
        return self.registry_data
    
    def get_service_config(self, service_name: str) -> Optional[Dict[str, Any]]:
        """
        获取特定服务的配置
        
        Args:
            service_name: 服务名称
            
        Returns:
            服务配置，如果不存在返回 None
        """
        return self.registry_data.get("services", {}).get(service_name)
    
    def get_global_config(self) -> Dict[str, Any]:
        """
        获取全局配置
        
        Returns:
            全局配置
        """
        return self.registry_data.get("global_config", {})
    
    def list_services(self, category: Optional[str] = None, enabled_only: bool = True) -> List[str]:
        """
        列出服务名称
        
        Args:
            category: 服务类别过滤
            enabled_only: 是否只返回启用的服务
            
        Returns:
            服务名称列表
        """
        services = self.registry_data.get("services", {})
        result = []
        
        for service_name, service_config in services.items():
            # 检查启用状态
            if enabled_only and not service_config.get("enabled", True):
                continue
            
            # 检查类别过滤
            if category and service_config.get("category") != category:
                continue
            
            result.append(service_name)
        
        return result
    
    def get_service_dependencies(self, service_name: str) -> List[str]:
        """
        获取服务依赖列表
        
        Args:
            service_name: 服务名称
            
        Returns:
            依赖服务列表
        """
        service_config = self.get_service_config(service_name)
        if not service_config:
            return []
        
        return service_config.get("dependencies", [])
    
    def get_service_strategies(self, service_name: str) -> List[Dict[str, Any]]:
        """
        获取服务策略列表
        
        Args:
            service_name: 服务名称
            
        Returns:
            策略列表
        """
        service_config = self.get_service_config(service_name)
        if not service_config:
            return []
        
        return service_config.get("strategies", [])
    
    def get_service_schema(self, service_name: str) -> Dict[str, Any]:
        """
        获取服务输入 Schema
        
        Args:
            service_name: 服务名称
            
        Returns:
            输入 Schema
        """
        service_config = self.get_service_config(service_name)
        if not service_config:
            return {}
        
        return service_config.get("schema", {})
    
    def get_service_output_schema(self, service_name: str) -> Dict[str, Any]:
        """
        获取服务输出 Schema
        
        Args:
            service_name: 服务名称
            
        Returns:
            输出 Schema
        """
        service_config = self.get_service_config(service_name)
        if not service_config:
            return {}
        
        return service_config.get("output_schema", {})
    
    async def reload_registry(self) -> Dict[str, Any]:
        """
        重新加载注册表
        
        Returns:
            重新加载的注册表数据
        """
        self.logger.info("Reloading registry...")
        return await self.load_registry(force_reload=True)
    
    def get_registry_status(self) -> Dict[str, Any]:
        """
        获取注册表状态
        
        Returns:
            注册表状态信息
        """
        services = self.registry_data.get("services", {})
        
        status = {
            "registry_path": str(self.registry_path),
            "last_modified": self.last_modified.isoformat() if self.last_modified else None,
            "version": self.registry_data.get("version"),
            "total_services": len(services),
            "enabled_services": len([s for s in services.values() if s.get("enabled", True)]),
            "disabled_services": len([s for s in services.values() if not s.get("enabled", True)]),
            "categories": {},
            "dependencies": {}
        }
        
        # 统计类别
        for service_name, service_config in services.items():
            category = service_config.get("category", "unknown")
            status["categories"][category] = status["categories"].get(category, 0) + 1
        
        # 统计依赖关系
        for service_name, service_config in services.items():
            dependencies = service_config.get("dependencies", [])
            if dependencies:
                status["dependencies"][service_name] = dependencies
        
        return status
    
    def validate_service_exists(self, service_name: str) -> bool:
        """
        验证服务是否存在
        
        Args:
            service_name: 服务名称
            
        Returns:
            服务是否存在
        """
        return service_name in self.registry_data.get("services", {})
    
    def validate_service_enabled(self, service_name: str) -> bool:
        """
        验证服务是否启用
        
        Args:
            service_name: 服务名称
            
        Returns:
            服务是否启用
        """
        service_config = self.get_service_config(service_name)
        if not service_config:
            return False
        
        return service_config.get("enabled", True)