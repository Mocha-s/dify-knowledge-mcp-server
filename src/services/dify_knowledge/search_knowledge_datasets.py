"""
Dify知识库搜索服务  
实现知识库内容语义检索的MCP工具，支持多种搜索策略
"""
import logging
from typing import Dict, Any, Optional
import time

from src.services.base.service_enhanced import BaseService, BaseStrategy, ServiceResponse
from src.client.dify_api_client import DifyAPIClient, load_dify_config, DifyAPIError
from src.protocol.error_handling import MCPException, MCPErrorCode


class DifySemanticSearchStrategy(BaseStrategy):
    """语义搜索策略"""
    
    def __init__(self, api_client: DifyAPIClient):
        super().__init__("semantic_search", "语义搜索策略")
        self.api_client = api_client
    
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        """执行语义搜索"""
        try:
            start_time = time.time()
            
            # 验证必需参数
            dataset_id = arguments.get("dataset_id")
            query = arguments.get("query")
            
            if not dataset_id:
                return ServiceResponse.error("缺少必需参数: dataset_id", strategy=self.name)
            if not query:
                return ServiceResponse.error("缺少必需参数: query", strategy=self.name)
            
            # 构建检索模型配置
            retrieval_model = arguments.get("retrieval_model", {})
            retrieval_config = {
                "search_method": "semantic_search",
                "reranking_enable": retrieval_model.get("reranking_enable", False),
                "top_k": retrieval_model.get("top_k", 3),
                "score_threshold": retrieval_model.get("score_threshold", 0.5)
            }
            
            if retrieval_model.get("reranking_model"):
                retrieval_config["reranking_model"] = retrieval_model["reranking_model"]
            
            # 构建查询参数
            query_params = {
                "query": query,
                "retrieval_model": retrieval_config
            }
            
            # 调用Dify API
            response_data = await self.api_client.search_dataset(dataset_id, query_params)
            
            # 格式化响应
            formatted_response = self._format_response(response_data, arguments)
            
            execution_time = int((time.time() - start_time) * 1000)
            
            return ServiceResponse.success(
                data=formatted_response,
                message=f"语义搜索完成，找到 {len(formatted_response['records'])} 个相关结果",
                strategy=self.name,
                execution_time=execution_time
            )
            
        except DifyAPIError as e:
            self.logger.error(f"Dify API错误: {str(e)}")
            return ServiceResponse.error(
                message=f"语义搜索失败: {str(e)}",
                strategy=self.name
            )
        except Exception as e:
            self.logger.error(f"策略执行异常: {str(e)}")
            return ServiceResponse.error(
                message=f"语义搜索执行失败: {str(e)}",
                strategy=self.name
            )
    
    def _format_response(self, response_data: Dict[str, Any], arguments: Dict[str, Any]) -> Dict[str, Any]:
        """格式化搜索响应"""
        records = response_data.get('records', [])
        
        # 格式化每个搜索结果
        formatted_records = []
        for record in records:
            formatted_record = {
                "content": record.get("content", ""),
                "score": record.get("score", 0.0),
                "document_id": record.get("document_id", ""),
                "document_name": record.get("document_name", ""),
                "segment_id": record.get("segment_id", ""),
                "metadata": record.get("metadata", {})
            }
            formatted_records.append(formatted_record)
        
        return {
            "records": formatted_records,
            "query": arguments.get("query", ""),
            "retrieval_model": arguments.get("retrieval_model", {}),
            "search_method": "semantic_search",
            "total_results": len(formatted_records)
        }


class DifyHybridSearchStrategy(BaseStrategy):
    """混合搜索策略(语义+全文)"""
    
    def __init__(self, api_client: DifyAPIClient):
        super().__init__("hybrid_search", "混合搜索策略(语义+全文)")
        self.api_client = api_client
    
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        """执行混合搜索"""
        try:
            start_time = time.time()
            
            # 验证必需参数
            dataset_id = arguments.get("dataset_id")
            query = arguments.get("query")
            
            if not dataset_id:
                return ServiceResponse.error("缺少必需参数: dataset_id", strategy=self.name)
            if not query:
                return ServiceResponse.error("缺少必需参数: query", strategy=self.name)
            
            # 构建检索模型配置
            retrieval_model = arguments.get("retrieval_model", {})
            retrieval_config = {
                "search_method": "hybrid_search",
                "reranking_enable": retrieval_model.get("reranking_enable", True),  # 混合搜索建议开启重排
                "top_k": retrieval_model.get("top_k", 5),  # 混合搜索可以返回更多结果
                "score_threshold": retrieval_model.get("score_threshold", 0.3)  # 降低阈值以包含更多结果
            }
            
            if retrieval_model.get("reranking_model"):
                retrieval_config["reranking_model"] = retrieval_model["reranking_model"]
            
            # 构建查询参数
            query_params = {
                "query": query,
                "retrieval_model": retrieval_config
            }
            
            # 调用Dify API
            response_data = await self.api_client.search_dataset(dataset_id, query_params)
            
            # 格式化响应，添加混合搜索特定的处理
            formatted_response = self._format_response(response_data, arguments)
            
            execution_time = int((time.time() - start_time) * 1000)
            
            return ServiceResponse.success(
                data=formatted_response,
                message=f"混合搜索完成，找到 {len(formatted_response['records'])} 个相关结果",
                strategy=self.name,
                execution_time=execution_time
            )
            
        except DifyAPIError as e:
            self.logger.error(f"Dify API错误: {str(e)}")
            return ServiceResponse.error(
                message=f"混合搜索失败: {str(e)}",
                strategy=self.name
            )
        except Exception as e:
            self.logger.error(f"策略执行异常: {str(e)}")
            return ServiceResponse.error(
                message=f"混合搜索执行失败: {str(e)}",
                strategy=self.name
            )
    
    def _format_response(self, response_data: Dict[str, Any], arguments: Dict[str, Any]) -> Dict[str, Any]:
        """格式化混合搜索响应"""
        records = response_data.get('records', [])
        
        # 格式化每个搜索结果，添加搜索方法标识
        formatted_records = []
        for record in records:
            formatted_record = {
                "content": record.get("content", ""),
                "score": record.get("score", 0.0),
                "document_id": record.get("document_id", ""),
                "document_name": record.get("document_name", ""),
                "segment_id": record.get("segment_id", ""),
                "metadata": {
                    **record.get("metadata", {}),
                    "search_method": "hybrid"
                }
            }
            formatted_records.append(formatted_record)
        
        # 按相似度分数排序
        formatted_records.sort(key=lambda x: x.get("score", 0), reverse=True)
        
        return {
            "records": formatted_records,
            "query": arguments.get("query", ""),
            "retrieval_model": arguments.get("retrieval_model", {}),
            "search_method": "hybrid_search",
            "total_results": len(formatted_records),
            "reranking_applied": arguments.get("retrieval_model", {}).get("reranking_enable", True)
        }


class DifyFullTextSearchStrategy(BaseStrategy):
    """全文搜索策略"""
    
    def __init__(self, api_client: DifyAPIClient):
        super().__init__("full_text_search", "全文搜索策略")
        self.api_client = api_client
    
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        """执行全文搜索"""
        try:
            start_time = time.time()
            
            # 验证必需参数
            dataset_id = arguments.get("dataset_id")
            query = arguments.get("query")
            
            if not dataset_id:
                return ServiceResponse.error("缺少必需参数: dataset_id", strategy=self.name)
            if not query:
                return ServiceResponse.error("缺少必需参数: query", strategy=self.name)
            
            # 构建检索模型配置
            retrieval_model = arguments.get("retrieval_model", {})
            retrieval_config = {
                "search_method": "full_text_search",
                "reranking_enable": retrieval_model.get("reranking_enable", False),
                "top_k": retrieval_model.get("top_k", 5),
                "score_threshold": retrieval_model.get("score_threshold", 0.1)  # 全文搜索可以使用更低的阈值
            }
            
            # 构建查询参数
            query_params = {
                "query": query,
                "retrieval_model": retrieval_config
            }
            
            # 调用Dify API
            response_data = await self.api_client.search_dataset(dataset_id, query_params)
            
            # 格式化响应
            formatted_response = self._format_response(response_data, arguments)
            
            execution_time = int((time.time() - start_time) * 1000)
            
            return ServiceResponse.success(
                data=formatted_response,
                message=f"全文搜索完成，找到 {len(formatted_response['records'])} 个匹配结果",
                strategy=self.name,
                execution_time=execution_time
            )
            
        except DifyAPIError as e:
            self.logger.error(f"Dify API错误: {str(e)}")
            return ServiceResponse.error(
                message=f"全文搜索失败: {str(e)}",
                strategy=self.name
            )
        except Exception as e:
            self.logger.error(f"策略执行异常: {str(e)}")
            return ServiceResponse.error(
                message=f"全文搜索执行失败: {str(e)}",
                strategy=self.name
            )
    
    def _format_response(self, response_data: Dict[str, Any], arguments: Dict[str, Any]) -> Dict[str, Any]:
        """格式化全文搜索响应"""
        records = response_data.get('records', [])
        
        # 格式化每个搜索结果
        formatted_records = []
        for record in records:
            formatted_record = {
                "content": record.get("content", ""),
                "score": record.get("score", 0.0),
                "document_id": record.get("document_id", ""),
                "document_name": record.get("document_name", ""),
                "segment_id": record.get("segment_id", ""),
                "metadata": {
                    **record.get("metadata", {}),
                    "search_method": "full_text"
                }
            }
            formatted_records.append(formatted_record)
        
        return {
            "records": formatted_records,
            "query": arguments.get("query", ""),
            "retrieval_model": arguments.get("retrieval_model", {}),
            "search_method": "full_text_search",
            "total_results": len(formatted_records)
        }


class DifySearchKnowledgeDatasetsService(BaseService):
    """
    Dify知识库搜索服务
    提供多种搜索策略的知识库内容检索功能
    """
    
    def __init__(self, service_name: str = "dify_search_knowledge_datasets", config: Optional[Dict[str, Any]] = None):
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
            self.register_strategy(DifySemanticSearchStrategy(self._api_client))
            self.register_strategy(DifyHybridSearchStrategy(self._api_client))
            self.register_strategy(DifyFullTextSearchStrategy(self._api_client))
            
            self.logger.info("Dify知识库搜索服务策略初始化完成")
            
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
                    service_config = registry.get('services', {}).get('dify_search_knowledge_datasets', {})
                    return service_config
            
            # 返回默认配置
            return {
                "schema": {
                    "type": "object",
                    "properties": {
                        "dataset_id": {"type": "string"},
                        "query": {"type": "string"},
                        "retrieval_model": {
                            "type": "object",
                            "properties": {
                                "search_method": {"type": "string", "enum": ["semantic_search", "full_text_search", "hybrid_search"]},
                                "reranking_enable": {"type": "boolean"},
                                "top_k": {"type": "integer", "minimum": 1, "maximum": 10},
                                "score_threshold": {"type": "number", "minimum": 0, "maximum": 1}
                            }
                        }
                    },
                    "required": ["dataset_id", "query"]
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
        async with DifySearchKnowledgeDatasetsService() as service:
            # 语义搜索示例
            result1 = await service.execute_tool({
                "dataset_id": "test-dataset-id",
                "query": "如何使用API",
                "retrieval_model": {
                    "search_method": "semantic_search",
                    "top_k": 3,
                    "score_threshold": 0.7
                }
            }, strategy_name="semantic_search")
            print("语义搜索结果:", result1.to_dict())
            
            # 混合搜索示例
            result2 = await service.execute_tool({
                "dataset_id": "test-dataset-id",
                "query": "API documentation",
                "retrieval_model": {
                    "search_method": "hybrid_search",
                    "reranking_enable": True,
                    "top_k": 5
                }
            }, strategy_name="hybrid_search")
            print("混合搜索结果:", result2.to_dict())
            
    except Exception as e:
        print(f"示例执行失败: {str(e)}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(example_usage())