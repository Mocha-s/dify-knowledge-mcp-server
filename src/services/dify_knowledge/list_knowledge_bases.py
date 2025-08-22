"""
Dify知识库列表服务
实现知识库列表检索的MCP工具，支持关键词和标签筛选
"""
import logging
from typing import Dict, Any, Optional
import time

from src.services.base.service_enhanced import BaseService, BaseStrategy, ServiceResponse
from src.client.dify_api_client import DifyAPIClient, load_dify_config, DifyAPIError
from src.protocol.error_handling import MCPException, MCPErrorCode


class DifyListDefaultStrategy(BaseStrategy):
    """基础列表检索策略"""
    
    def __init__(self, api_client: DifyAPIClient):
        super().__init__("default", "基础列表检索")
        self.api_client = api_client
    
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        """执行基础列表检索"""
        try:
            start_time = time.time()
            
            # 构建查询参数
            query_params = {
                "limit": arguments.get("limit", 20),
                "offset": arguments.get("offset", 0)
            }
            
            # 调用Dify API
            response_data = await self.api_client.list_datasets(query_params)
            
            # 格式化响应
            formatted_response = self._format_response(response_data, arguments)
            
            execution_time = int((time.time() - start_time) * 1000)
            
            return ServiceResponse.success(
                data=formatted_response,
                message=f"成功获取知识库列表，共 {formatted_response['total']} 个",
                strategy=self.name,
                execution_time=execution_time
            )
            
        except DifyAPIError as e:
            self.logger.error(f"Dify API错误: {str(e)}")
            return ServiceResponse.error(
                message=f"获取知识库列表失败: {str(e)}",
                strategy=self.name
            )
        except Exception as e:
            self.logger.error(f"策略执行异常: {str(e)}")
            return ServiceResponse.error(
                message=f"列表检索执行失败: {str(e)}",
                strategy=self.name
            )
    
    def _format_response(self, response_data: Dict[str, Any], arguments: Dict[str, Any]) -> Dict[str, Any]:
        """格式化响应数据"""
        datasets = response_data.get('data', [])
        total = response_data.get('total', len(datasets))
        limit = arguments.get("limit", 20)
        offset = arguments.get("offset", 0)
        
        # 格式化每个知识库信息
        formatted_datasets = []
        for dataset in datasets:
            formatted_dataset = {
                "id": dataset.get("id", ""),
                "name": dataset.get("name", ""),
                "description": dataset.get("description", ""),
                "created_at": dataset.get("created_at", ""),
                "updated_at": dataset.get("updated_at", ""),
                "document_count": dataset.get("document_count", 0),
                "tags": dataset.get("tags", [])
            }
            formatted_datasets.append(formatted_dataset)
        
        return {
            "datasets": formatted_datasets,
            "total": total,
            "has_more": (offset + limit) < total,
            "current_offset": offset,
            "limit": limit
        }


class DifyListFilteredStrategy(BaseStrategy):
    """支持筛选的列表检索策略"""
    
    def __init__(self, api_client: DifyAPIClient):
        super().__init__("filtered", "支持筛选的列表检索")
        self.api_client = api_client
    
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        """执行支持筛选的列表检索"""
        try:
            start_time = time.time()
            
            # 构建查询参数，包含筛选条件
            query_params = {
                "limit": arguments.get("limit", 20),
                "offset": arguments.get("offset", 0),
                "keyword": arguments.get("keyword"),
                "tags": arguments.get("tags", [])
            }
            
            # 调用Dify API
            response_data = await self.api_client.list_datasets(query_params)
            
            # 应用额外筛选（如果API不直接支持）
            filtered_data = self._apply_additional_filters(response_data, arguments)
            
            # 格式化响应
            formatted_response = self._format_response(filtered_data, arguments)
            
            execution_time = int((time.time() - start_time) * 1000)
            
            filter_info = self._get_filter_info(arguments)
            message = f"成功获取知识库列表（{filter_info}），共 {formatted_response['total']} 个"
            
            return ServiceResponse.success(
                data=formatted_response,
                message=message,
                strategy=self.name,
                execution_time=execution_time
            )
            
        except DifyAPIError as e:
            self.logger.error(f"Dify API错误: {str(e)}")
            return ServiceResponse.error(
                message=f"筛选知识库列表失败: {str(e)}",
                strategy=self.name
            )
        except Exception as e:
            self.logger.error(f"策略执行异常: {str(e)}")
            return ServiceResponse.error(
                message=f"筛选检索执行失败: {str(e)}",
                strategy=self.name
            )
    
    def _apply_additional_filters(self, response_data: Dict[str, Any], 
                                arguments: Dict[str, Any]) -> Dict[str, Any]:
        """应用额外的客户端筛选"""
        datasets = response_data.get('data', [])
        
        # 关键词筛选（如果API没有处理）
        keyword = arguments.get("keyword")
        if keyword:
            keyword_lower = keyword.lower()
            datasets = [
                dataset for dataset in datasets
                if keyword_lower in dataset.get("name", "").lower() or
                   keyword_lower in dataset.get("description", "").lower()
            ]
        
        # 标签筛选（如果API没有处理）
        tags = arguments.get("tags", [])
        if tags:
            target_tags = set(tag.lower() for tag in tags)
            datasets = [
                dataset for dataset in datasets
                if target_tags.intersection(set(tag.lower() for tag in dataset.get("tags", [])))
            ]
        
        return {
            **response_data,
            'data': datasets,
            'total': len(datasets)
        }
    
    def _format_response(self, response_data: Dict[str, Any], arguments: Dict[str, Any]) -> Dict[str, Any]:
        """格式化响应数据"""
        datasets = response_data.get('data', [])
        total = response_data.get('total', len(datasets))
        limit = arguments.get("limit", 20)
        offset = arguments.get("offset", 0)
        
        # 应用分页（筛选后的分页）
        paginated_datasets = datasets[offset:offset + limit]
        
        # 格式化每个知识库信息
        formatted_datasets = []
        for dataset in paginated_datasets:
            formatted_dataset = {
                "id": dataset.get("id", ""),
                "name": dataset.get("name", ""),
                "description": dataset.get("description", ""),
                "created_at": dataset.get("created_at", ""),
                "updated_at": dataset.get("updated_at", ""),
                "document_count": dataset.get("document_count", 0),
                "tags": dataset.get("tags", [])
            }
            formatted_datasets.append(formatted_dataset)
        
        return {
            "datasets": formatted_datasets,
            "total": total,
            "has_more": (offset + limit) < total,
            "current_offset": offset,
            "limit": limit,
            "applied_filters": {
                "keyword": arguments.get("keyword"),
                "tags": arguments.get("tags", [])
            }
        }
    
    def _get_filter_info(self, arguments: Dict[str, Any]) -> str:
        """获取筛选条件描述"""
        filters = []
        
        if arguments.get("keyword"):
            filters.append(f"关键词: {arguments['keyword']}")
        
        if arguments.get("tags"):
            filters.append(f"标签: {', '.join(arguments['tags'])}")
        
        return "应用筛选: " + ", ".join(filters) if filters else "无筛选条件"


class DifyListKnowledgeBasesService(BaseService):
    """
    Dify知识库列表服务
    提供获取和筛选知识库列表的功能
    """
    
    def __init__(self, service_name: str = "dify_list_knowledge_bases", config: Optional[Dict[str, Any]] = None):
        # 加载配置
        if config is None:
            config = self._load_service_config()
        
        super().__init__(service_name, config)
        
        # 初始化API客户端
        self._api_client: Optional[DifyAPIClient] = None
    
    def _initialize_strategies(self) -> None:
        """初始化可用策略"""
        try:
            # 创建Dify API客户端
            dify_config = load_dify_config()
            self._api_client = DifyAPIClient(dify_config)
            
            # 注册策略
            self.register_strategy(DifyListDefaultStrategy(self._api_client))
            self.register_strategy(DifyListFilteredStrategy(self._api_client))
            
            self.logger.info("Dify知识库列表服务策略初始化完成")
            
        except Exception as e:
            self.logger.error(f"策略初始化失败: {str(e)}")
            raise MCPException(
                f"服务初始化失败: {str(e)}",
                MCPErrorCode.CONFIGURATION_ERROR
            )
    
    def _load_service_config(self) -> Dict[str, Any]:
        """加载服务配置"""
        try:
            import json
            import os
            
            # 从注册表加载配置
            registry_path = "/opt/dify-knowledge-mcp-server/src/registry/tools.json"
            if os.path.exists(registry_path):
                with open(registry_path, 'r', encoding='utf-8') as f:
                    registry = json.load(f)
                    service_config = registry.get('services', {}).get('dify_list_knowledge_bases', {})
                    return service_config
            
            # 返回默认配置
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
            
        except Exception as e:
            self.logger.warning(f"加载服务配置失败: {str(e)}")
            return {}
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        if self._api_client:
            await self._api_client.__aenter__()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        if self._api_client:
            await self._api_client.__aexit__(exc_type, exc_val, exc_tb)
    
    async def health_check(self) -> Dict[str, Any]:
        """健康检查"""
        try:
            if self._api_client:
                return await self._api_client.health_check()
            else:
                return {
                    "status": "unhealthy",
                    "error": "API客户端未初始化"
                }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e)
            }


# 使用示例
async def example_usage():
    """使用示例"""
    try:
        async with DifyListKnowledgeBasesService() as service:
            # 基础列表查询
            result1 = await service.execute_tool({"limit": 10})
            print("基础查询结果:", result1.to_dict())
            
            # 筛选查询
            result2 = await service.execute_tool(
                {"keyword": "文档", "tags": ["重要"], "limit": 5},
                strategy_name="filtered"
            )
            print("筛选查询结果:", result2.to_dict())
            
    except Exception as e:
        print(f"示例执行失败: {str(e)}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(example_usage())