"""
Dify知识库详情服务
实现知识库详细信息获取的MCP工具，支持基础和详细信息获取策略
"""
import logging
from typing import Dict, Any, Optional
import time

from src.services.base.service_enhanced import BaseService, BaseStrategy, ServiceResponse
from src.client.dify_api_client import DifyAPIClient, load_dify_config, DifyAPIError
from src.protocol.error_handling import MCPException, MCPErrorCode


class DifyBasicDetailsStrategy(BaseStrategy):
    """基础信息获取策略"""
    
    def __init__(self, api_client: DifyAPIClient):
        super().__init__("basic_details", "基础信息获取")
        self.api_client = api_client
    
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        """执行基础信息获取"""
        try:
            start_time = time.time()
            
            # 验证必需参数
            dataset_id = arguments.get("dataset_id")
            if not dataset_id:
                return ServiceResponse.error("缺少必需参数: dataset_id", strategy=self.name)
            
            # 调用Dify API获取基础信息
            response_data = await self.api_client.get_dataset_details(
                dataset_id, 
                include_documents=False
            )
            
            # 格式化响应
            formatted_response = self._format_response(response_data, arguments)
            
            execution_time = int((time.time() - start_time) * 1000)
            
            return ServiceResponse.success(
                data=formatted_response,
                message=f"成功获取知识库基础信息: {formatted_response['name']}",
                strategy=self.name,
                execution_time=execution_time
            )
            
        except DifyAPIError as e:
            self.logger.error(f"Dify API错误: {str(e)}")
            return ServiceResponse.error(
                message=f"获取知识库详情失败: {str(e)}",
                strategy=self.name
            )
        except Exception as e:
            self.logger.error(f"策略执行异常: {str(e)}")
            return ServiceResponse.error(
                message=f"基础信息获取执行失败: {str(e)}",
                strategy=self.name
            )
    
    def _format_response(self, response_data: Dict[str, Any], arguments: Dict[str, Any]) -> Dict[str, Any]:
        """格式化基础信息响应"""
        return {
            "id": response_data.get("id", ""),
            "name": response_data.get("name", ""),
            "description": response_data.get("description", ""),
            "created_at": response_data.get("created_at", ""),
            "updated_at": response_data.get("updated_at", ""),
            "document_count": response_data.get("document_count", 0),
            "word_count": response_data.get("word_count", 0),
            "tags": response_data.get("tags", []),
            "indexing_technique": response_data.get("indexing_technique", ""),
            "embedding_model": response_data.get("embedding_model", ""),
            "retrieval_model": response_data.get("retrieval_model", {}),
            "data_source_type": response_data.get("data_source_type", ""),
            "permission": response_data.get("permission", ""),
            "provider": response_data.get("provider", "")
        }


class DifyDetailedStrategy(BaseStrategy):
    """包含文档列表的详细信息获取策略"""
    
    def __init__(self, api_client: DifyAPIClient):
        super().__init__("detailed", "包含文档列表的详细信息")
        self.api_client = api_client
    
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        """执行详细信息获取"""
        try:
            start_time = time.time()
            
            # 验证必需参数
            dataset_id = arguments.get("dataset_id")
            if not dataset_id:
                return ServiceResponse.error("缺少必需参数: dataset_id", strategy=self.name)
            
            # 确定是否包含文档列表
            include_documents = arguments.get("include_documents", True)
            
            # 调用Dify API获取详细信息
            response_data = await self.api_client.get_dataset_details(
                dataset_id, 
                include_documents=include_documents
            )
            
            # 格式化响应
            formatted_response = self._format_response(response_data, arguments)
            
            execution_time = int((time.time() - start_time) * 1000)
            
            document_info = f"，包含 {len(formatted_response.get('documents', []))} 个文档" if include_documents else ""
            
            return ServiceResponse.success(
                data=formatted_response,
                message=f"成功获取知识库详细信息: {formatted_response['name']}{document_info}",
                strategy=self.name,
                execution_time=execution_time
            )
            
        except DifyAPIError as e:
            self.logger.error(f"Dify API错误: {str(e)}")
            return ServiceResponse.error(
                message=f"获取知识库详细信息失败: {str(e)}",
                strategy=self.name
            )
        except Exception as e:
            self.logger.error(f"策略执行异常: {str(e)}")
            return ServiceResponse.error(
                message=f"详细信息获取执行失败: {str(e)}",
                strategy=self.name
            )
    
    def _format_response(self, response_data: Dict[str, Any], arguments: Dict[str, Any]) -> Dict[str, Any]:
        """格式化详细信息响应"""
        # 基础信息
        formatted_response = {
            "id": response_data.get("id", ""),
            "name": response_data.get("name", ""),
            "description": response_data.get("description", ""),
            "created_at": response_data.get("created_at", ""),
            "updated_at": response_data.get("updated_at", ""),
            "document_count": response_data.get("document_count", 0),
            "word_count": response_data.get("word_count", 0),
            "tags": response_data.get("tags", []),
            "indexing_technique": response_data.get("indexing_technique", ""),
            "embedding_model": response_data.get("embedding_model", ""),
            "retrieval_model": response_data.get("retrieval_model", {}),
            "data_source_type": response_data.get("data_source_type", ""),
            "permission": response_data.get("permission", ""),
            "provider": response_data.get("provider", "")
        }
        
        # 添加文档列表（如果包含）
        if "documents" in response_data:
            documents = response_data["documents"]
            formatted_documents = []
            
            for doc in documents:
                formatted_doc = {
                    "id": doc.get("id", ""),
                    "name": doc.get("name", ""),
                    "created_at": doc.get("created_at", ""),
                    "updated_at": doc.get("updated_at", ""),
                    "word_count": doc.get("word_count", 0),
                    "status": doc.get("status", ""),
                    "file_type": doc.get("file_type", ""),
                    "file_size": doc.get("file_size", 0),
                    "indexing_status": doc.get("indexing_status", ""),
                    "error_message": doc.get("error_message", ""),
                    "processing_started_at": doc.get("processing_started_at", ""),
                    "processing_completed_at": doc.get("processing_completed_at", "")
                }
                formatted_documents.append(formatted_doc)
            
            formatted_response["documents"] = formatted_documents
        
        # 添加统计信息
        formatted_response["statistics"] = self._calculate_statistics(
            response_data, 
            formatted_response.get("documents", [])
        )
        
        return formatted_response
    
    def _calculate_statistics(self, response_data: Dict[str, Any], documents: list) -> Dict[str, Any]:
        """计算统计信息"""
        statistics = {
            "total_documents": len(documents),
            "total_word_count": response_data.get("word_count", 0),
            "avg_words_per_document": 0
        }
        
        if documents:
            # 按状态统计文档
            status_count = {}
            for doc in documents:
                status = doc.get("status", "unknown")
                status_count[status] = status_count.get(status, 0) + 1
            
            statistics["documents_by_status"] = status_count
            
            # 按文件类型统计
            file_type_count = {}
            for doc in documents:
                file_type = doc.get("file_type", "unknown")
                file_type_count[file_type] = file_type_count.get(file_type, 0) + 1
            
            statistics["documents_by_file_type"] = file_type_count
            
            # 计算平均字数
            total_words = sum(doc.get("word_count", 0) for doc in documents)
            if total_words > 0 and len(documents) > 0:
                statistics["avg_words_per_document"] = total_words / len(documents)
        
        return statistics


class DifyGetKnowledgeBaseDetailsService(BaseService):
    """
    Dify知识库详情服务
    提供知识库详细信息获取功能
    """
    
    def __init__(self, service_name: str = "dify_get_knowledge_base_details", config: Optional[Dict[str, Any]] = None):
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
            self.register_strategy(DifyBasicDetailsStrategy(self._api_client))
            self.register_strategy(DifyDetailedStrategy(self._api_client))
            
            self.logger.info("Dify知识库详情服务策略初始化完成")
            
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
                    service_config = registry.get('services', {}).get('dify_get_knowledge_base_details', {})
                    return service_config
            
            # 返回默认配置
            return {
                "schema": {
                    "type": "object",
                    "properties": {
                        "dataset_id": {"type": "string"},
                        "include_documents": {"type": "boolean", "default": False}
                    },
                    "required": ["dataset_id"]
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
        async with DifyGetKnowledgeBaseDetailsService() as service:
            # 基础详情查询
            result1 = await service.execute_tool({
                "dataset_id": "test-dataset-id"
            }, strategy_name="basic_details")
            print("基础详情结果:", result1.to_dict())
            
            # 详细信息查询（包含文档列表）
            result2 = await service.execute_tool({
                "dataset_id": "test-dataset-id",
                "include_documents": True
            }, strategy_name="detailed")
            print("详细信息结果:", result2.to_dict())
            
    except Exception as e:
        print(f"示例执行失败: {str(e)}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(example_usage())