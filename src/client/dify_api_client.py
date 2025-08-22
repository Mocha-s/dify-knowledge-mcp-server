"""
Dify API客户端 - 统一的Dify知识库API访问层
实现认证、重试、超时处理和异步HTTP调用
"""
import asyncio
import logging
import time
from typing import Dict, Any, Optional, List, Union
import aiohttp
import json
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum

from src.protocol.error_handling import MCPException, MCPErrorCode


class DifyAPIError(MCPException):
    """Dify API特定错误"""
    def __init__(self, message: str, status_code: Optional[int] = None, 
                 response_data: Optional[Dict[str, Any]] = None):
        details = {"status_code": status_code} if status_code else {}
        if response_data:
            details["response_data"] = response_data
        super().__init__(message, MCPErrorCode.TOOL_EXECUTION_ERROR, details)
        self.status_code = status_code
        self.response_data = response_data


class DifyAuthenticationError(DifyAPIError):
    """Dify API认证错误"""
    def __init__(self, message: str = "API认证失败，请检查API密钥"):
        super().__init__(message, 401)


class DifyRateLimitError(DifyAPIError):
    """Dify API速率限制错误"""
    def __init__(self, message: str = "请求频率超限，请稍后重试", retry_after: int = 60):
        super().__init__(message, 429)
        self.retry_after = retry_after


@dataclass
class DifyConfig:
    """Dify配置数据类"""
    api_base_url: str
    api_key: str
    timeout_seconds: int = 30
    max_retries: int = 3
    retry_backoff_factor: float = 2.0
    retry_on_status: List[int] = None
    
    def __post_init__(self):
        if self.retry_on_status is None:
            self.retry_on_status = [429, 500, 502, 503, 504]


class RetryPolicy:
    """重试策略"""
    
    def __init__(self, max_retries: int, backoff_factor: float, retry_on_status: List[int]):
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self.retry_on_status = set(retry_on_status)
    
    def should_retry(self, attempt: int, status_code: Optional[int], exception: Optional[Exception]) -> bool:
        """判断是否应该重试"""
        if attempt >= self.max_retries:
            return False
        
        # 网络错误重试
        if exception and isinstance(exception, (aiohttp.ClientError, asyncio.TimeoutError)):
            return True
        
        # HTTP状态码重试
        if status_code and status_code in self.retry_on_status:
            return True
        
        return False
    
    def get_backoff_delay(self, attempt: int) -> float:
        """计算退避延时"""
        return min(60, (self.backoff_factor ** attempt))


class DifyAPIClient:
    """
    统一的Dify API客户端
    实现认证、重试、超时处理和异步HTTP调用
    """
    
    def __init__(self, config: Union[DifyConfig, Dict[str, Any]]):
        # 如果传入字典，转换为DifyConfig对象
        if isinstance(config, dict):
            self.config = DifyConfig(
                api_key=config.get('api_key', ''),
                api_base_url=config.get('base_url', config.get('api_base_url', 'https://api.dify.ai/v1')),
                timeout_seconds=config.get('timeout', config.get('timeout_seconds', 30)),
                max_retries=config.get('max_retries', 3),
                retry_backoff_factor=config.get('retry_backoff_factor', 2.0)
            )
        else:
            self.config = config
            
        self.session: Optional[aiohttp.ClientSession] = None
        self.retry_policy = RetryPolicy(
            self.config.max_retries, 
            self.config.retry_backoff_factor, 
            self.config.retry_on_status
        )
        self.logger = logging.getLogger('dify.api_client')
        
        # 错误码映射
        self.error_mapping = {
            401: DifyAuthenticationError,
            403: lambda msg: DifyAPIError(f"访问权限不足: {msg}", 403),
            404: lambda msg: DifyAPIError(f"知识库不存在: {msg}", 404),
            429: DifyRateLimitError,
            500: lambda msg: DifyAPIError(f"Dify服务内部错误: {msg}", 500)
        }
    
    # 便利属性，用于向后兼容
    @property
    def base_url(self) -> str:
        return self.config.api_base_url
    
    @property
    def api_key(self) -> str:
        return self.config.api_key
    
    @property
    def timeout(self) -> int:
        return self.config.timeout_seconds
    
    @property
    def max_retries(self) -> int:
        return self.config.max_retries
    
    def _validate_config(self, config: Dict[str, Any]) -> bool:
        """验证配置有效性"""
        required_fields = ['api_key', 'base_url']
        return all(config.get(field) for field in required_fields)
    
    def _is_retryable_error(self, error: Exception) -> bool:
        """判断错误是否可重试"""
        retryable_types = (
            aiohttp.ClientError,
            aiohttp.ClientTimeout,
            asyncio.TimeoutError,
            ConnectionError
        )
        
        # Check for specific exception types
        if isinstance(error, retryable_types):
            return True
        
        # Check for generic connection-related errors by message content
        error_message = str(error).lower()
        connection_keywords = ['connection', 'timeout', 'network', 'unreachable', 'refused']
        return any(keyword in error_message for keyword in connection_keywords)
    
    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self._ensure_session()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.close()
    
    async def _ensure_session(self) -> None:
        """确保HTTP会话可用"""
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=self.config.timeout_seconds)
            connector = aiohttp.TCPConnector(
                limit=10,  # 连接池大小
                keepalive_timeout=30,
                enable_cleanup_closed=True
            )
            
            self.session = aiohttp.ClientSession(
                timeout=timeout,
                connector=connector,
                headers=self._get_default_headers()
            )
            
            self.logger.info(f"创建Dify API会话，目标: {self.config.api_base_url}")
    
    def _get_default_headers(self) -> Dict[str, str]:
        """获取默认请求头"""
        return {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "dify-knowledge-mcp-server/1.0.0",
            "Accept": "application/json"
        }
    
    async def close(self) -> None:
        """关闭HTTP会话"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.logger.info("Dify API会话已关闭")
    
    async def list_datasets(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取知识库列表
        
        Args:
            params: 查询参数 (keyword, tags, limit, offset)
            
        Returns:
            知识库列表数据
        """
        query_params = {}
        
        # 构建查询参数
        if params.get('keyword'):
            query_params['keyword'] = params['keyword']
        
        if params.get('limit'):
            query_params['limit'] = params['limit']
        else:
            query_params['limit'] = 20  # 默认限制
            
        if params.get('offset'):
            query_params['page'] = (params['offset'] // query_params['limit']) + 1
        
        self.logger.info(f"获取知识库列表，参数: {query_params}")
        
        response_data = await self._make_request(
            "GET", 
            "/datasets", 
            params=query_params
        )
        
        # 处理标签过滤（如果API不直接支持，需要客户端过滤）
        if params.get('tags') and response_data.get('data'):
            filtered_datasets = []
            target_tags = set(params['tags'])
            
            for dataset in response_data['data']:
                dataset_tags = set(dataset.get('tags', []))
                if target_tags.intersection(dataset_tags):
                    filtered_datasets.append(dataset)
                    
            response_data['data'] = filtered_datasets
            response_data['total'] = len(filtered_datasets)
        
        return response_data
    
    async def search_dataset(self, dataset_id: str, query_params: Dict[str, Any]) -> Dict[str, Any]:
        """
        搜索知识库内容
        
        Args:
            dataset_id: 知识库ID
            query_params: 搜索参数和检索配置
            
        Returns:
            搜索结果数据
        """
        if not dataset_id:
            raise ValueError("dataset_id不能为空")
        
        if not query_params.get('query'):
            raise ValueError("查询内容不能为空")
        
        # 构建请求体
        request_body = {
            "query": query_params['query'],
            "retrieval_model": query_params.get('retrieval_model', {
                "search_method": "semantic_search",
                "reranking_enable": False,
                "top_k": 3,
                "score_threshold_enabled": False,
                "score_threshold": 0.5
            })
        }
        
        # 确保retrieval_model包含必需的score_threshold_enabled参数
        if 'score_threshold_enabled' not in request_body['retrieval_model']:
            request_body['retrieval_model']['score_threshold_enabled'] = False
        
        self.logger.info(f"搜索知识库 {dataset_id}，查询: {query_params['query'][:50]}...")
        
        return await self._make_request(
            "POST",
            f"/datasets/{dataset_id}/retrieve",
            json=request_body
        )
    
    async def get_dataset_details(self, dataset_id: str, include_documents: bool = False) -> Dict[str, Any]:
        """
        获取知识库详细信息
        
        Args:
            dataset_id: 知识库ID
            include_documents: 是否包含文档列表
            
        Returns:
            知识库详细信息
        """
        if not dataset_id:
            raise ValueError("dataset_id不能为空")
        
        self.logger.info(f"获取知识库详情 {dataset_id}，包含文档: {include_documents}")
        
        # 获取基本信息
        basic_info = await self._make_request("GET", f"/datasets/{dataset_id}")
        
        # 如果需要文档列表，额外请求
        if include_documents:
            try:
                documents = await self._make_request(
                    "GET", 
                    f"/datasets/{dataset_id}/documents",
                    params={"limit": 100}  # 限制返回数量避免过大响应
                )
                basic_info['documents'] = documents.get('data', [])
            except DifyAPIError as e:
                # 如果文档接口不可用，记录警告但不失败
                self.logger.warning(f"无法获取知识库文档列表: {str(e)}")
                basic_info['documents'] = []
        
        return basic_info
    
    async def _make_request(self, method: str, endpoint: str, 
                           params: Optional[Dict[str, Any]] = None,
                           json: Optional[Dict[str, Any]] = None,
                           headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        统一的API请求方法，包含重试和错误处理
        
        Args:
            method: HTTP方法
            endpoint: API端点
            params: 查询参数
            json: JSON请求体
            headers: 额外请求头
            
        Returns:
            响应数据
            
        Raises:
            DifyAPIError: API调用失败
        """
        await self._ensure_session()
        
        url = f"{self.config.api_base_url.rstrip('/')}{endpoint}"
        
        # 合并请求头
        request_headers = self._get_default_headers()
        if headers:
            request_headers.update(headers)
        
        attempt = 0
        last_exception = None
        
        while attempt <= self.config.max_retries:
            try:
                start_time = time.time()
                
                self.logger.debug(f"请求 {method} {url}，尝试 {attempt + 1}/{self.config.max_retries + 1}")
                
                async with self.session.request(
                    method, 
                    url, 
                    params=params,
                    json=json,
                    headers=request_headers
                ) as response:
                    
                    execution_time = int((time.time() - start_time) * 1000)
                    self.logger.debug(f"请求完成，状态码: {response.status}，耗时: {execution_time}ms")
                    
                    # 读取响应内容
                    try:
                        response_data = await response.json()
                    except aiohttp.ContentTypeError:
                        response_text = await response.text()
                        self.logger.error(f"非JSON响应: {response_text[:200]}")
                        response_data = {"error": "非JSON响应", "content": response_text}
                    
                    # 成功响应
                    if 200 <= response.status < 300:
                        return response_data
                    
                    # 错误响应处理
                    if self.retry_policy.should_retry(attempt, response.status, None):
                        delay = self.retry_policy.get_backoff_delay(attempt)
                        self.logger.warning(
                            f"请求失败 (状态码: {response.status})，{delay}秒后重试"
                        )
                        await asyncio.sleep(delay)
                        attempt += 1
                        continue
                    
                    # 不重试的错误，直接抛出
                    error_message = response_data.get('message', f'HTTP {response.status} 错误')
                    if response.status in self.error_mapping:
                        raise self.error_mapping[response.status](error_message)
                    else:
                        raise DifyAPIError(
                            error_message, 
                            response.status, 
                            response_data
                        )
            
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                last_exception = e
                
                if self.retry_policy.should_retry(attempt, None, e):
                    delay = self.retry_policy.get_backoff_delay(attempt)
                    self.logger.warning(f"网络错误: {str(e)}，{delay}秒后重试")
                    await asyncio.sleep(delay)
                    attempt += 1
                    continue
                
                # 网络异常不重试
                raise DifyAPIError(
                    f"网络请求失败: {str(e)}", 
                    details={"exception_type": type(e).__name__}
                )
        
        # 所有重试都失败
        if last_exception:
            raise DifyAPIError(
                f"请求在 {self.config.max_retries} 次重试后仍然失败: {str(last_exception)}",
                details={"final_exception": type(last_exception).__name__}
            )
    
    async def health_check(self) -> Dict[str, Any]:
        """健康检查"""
        try:
            # 尝试获取知识库列表来验证连接
            result = await self.list_datasets({"limit": 1})
            return {
                "status": "healthy",
                "api_accessible": True,
                "response_time_ms": None  # 可以从_make_request中获取
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "api_accessible": False,
                "error": str(e)
            }


# 配置加载函数
def load_dify_config() -> DifyConfig:
    """
    从环境变量和配置文件加载Dify配置
    
    Returns:
        DifyConfig配置对象
        
    Raises:
        ValueError: 配置缺失或无效
    """
    import os
    
    api_key = os.getenv("DIFY_API_KEY")
    if not api_key:
        raise ValueError("DIFY_API_KEY环境变量未设置")
    
    return DifyConfig(
        api_base_url=os.getenv("DIFY_API_BASE_URL", "https://api.dify.ai/v1"),
        api_key=api_key,
        timeout_seconds=int(os.getenv("DIFY_TIMEOUT", "30")),
        max_retries=int(os.getenv("DIFY_MAX_RETRIES", "3")),
        retry_backoff_factor=float(os.getenv("DIFY_RETRY_BACKOFF", "2.0"))
    )


# 使用示例
async def example_usage():
    """使用示例"""
    try:
        config = load_dify_config()
        
        async with DifyAPIClient(config) as client:
            # 健康检查
            health = await client.health_check()
            print(f"健康状态: {health}")
            
            # 获取知识库列表
            datasets = await client.list_datasets({"limit": 5})
            print(f"知识库数量: {datasets.get('total', 0)}")
            
            # 如果有知识库，进行搜索测试
            if datasets.get('data') and len(datasets['data']) > 0:
                dataset_id = datasets['data'][0]['id']
                
                # 搜索测试
                search_results = await client.search_dataset(
                    dataset_id, 
                    {"query": "测试查询", "retrieval_model": {"top_k": 3}}
                )
                print(f"搜索结果数: {len(search_results.get('records', []))}")
                
                # 获取详情
                details = await client.get_dataset_details(dataset_id, include_documents=True)
                print(f"知识库名称: {details.get('name', 'Unknown')}")
    
    except Exception as e:
        print(f"示例执行失败: {str(e)}")


if __name__ == "__main__":
    import asyncio
    asyncio.run(example_usage())