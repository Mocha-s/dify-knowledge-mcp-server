# Dify Knowledge Base Integration - Technical Implementation Specification

## Problem Statement

- **Business Issue**: 需要为MCP客户端提供访问Dify知识库的能力，包括列举知识库、获取详情和语义检索功能
- **Current State**: 现有MCP服务架构已搭建完成，但缺少具体的Dify API集成服务
- **Expected Outcome**: 实现3个MCP工具，通过标准MCP 2025-06-18协议提供Dify知识库访问能力，支持配置化API认证、错误重试和流式输出

## Solution Overview

- **Approach**: 基于现有MCP服务架构模板，使用BaseService/Strategy模式实现Dify API客户端和3个知识库操作工具
- **Core Changes**: 
  1. 创建DifyAPIClient统一API访问层
  2. 实现3个服务类：DifyListKnowledgeBasesService、DifySearchKnowledgeDatasetsService、DifyGetKnowledgeBaseDetailsService
  3. 添加注册表配置和安全配置管理
  4. 集成重试机制和错误处理
- **Success Criteria**: MCP工具能够成功调用Dify API、返回符合协议的结果格式、具备完整错误处理和重试能力

## Technical Implementation

### Database Changes
- **No Database Changes Required**: 本项目为API代理服务，不需要数据库修改

### Code Changes

#### 新增文件结构
```
src/
├── client/
│   └── dify_api_client.py              # Dify API客户端统一封装
├── services/
│   └── dify_knowledge/
│       ├── __init__.py
│       ├── list_knowledge_bases.py     # 知识库列表服务
│       ├── search_knowledge_datasets.py # 知识库搜索服务
│       └── get_knowledge_base_details.py # 知识库详情服务
├── registry/
│   ├── __init__.py
│   └── tools.json                      # 工具注册配置
└── config/
    └── dify_config.json               # Dify API配置模板
```

#### 主要代码修改

**1. src/client/dify_api_client.py** - 新增文件
- 实现统一的Dify API访问层
- 包含认证、重试、超时处理
- 支持异步HTTP调用

**2. src/services/dify_knowledge/*.py** - 新增3个服务文件
- 继承BaseService，实现strategy模式
- 每个服务对应一个MCP工具
- 统一的错误处理和结果转换

**3. src/registry/tools.json** - 新增注册表配置
- 定义3个工具的元数据和Schema
- 配置策略和依赖关系

**4. config/dify_config.json** - 新增配置文件
- API认证信息模板
- 重试和超时配置

### API Changes

#### MCP工具端点

**1. dify_list_knowledge_bases**
```json
{
  "name": "dify_list_knowledge_bases",
  "title": "获取Dify知识库列表",
  "description": "检索用户可访问的知识库列表，支持关键词筛选和标签过滤",
  "inputSchema": {
    "type": "object",
    "properties": {
      "keyword": {"type": "string", "description": "搜索关键词(可选)"},
      "tags": {"type": "array", "items": {"type": "string"}, "description": "标签筛选(可选)"},
      "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
      "offset": {"type": "integer", "minimum": 0, "default": 0}
    },
    "required": []
  }
}
```

**2. dify_search_knowledge_datasets**
```json
{
  "name": "dify_search_knowledge_datasets",
  "title": "搜索知识库内容",
  "description": "在指定知识库中进行语义检索，返回相关文档片段和相似度分数",
  "inputSchema": {
    "type": "object",
    "properties": {
      "dataset_id": {"type": "string", "description": "知识库ID"},
      "query": {"type": "string", "description": "搜索查询"},
      "retrieval_model": {
        "type": "object",
        "properties": {
          "search_method": {"type": "string", "enum": ["semantic_search", "full_text_search", "hybrid_search"], "default": "semantic_search"},
          "reranking_enable": {"type": "boolean", "default": false},
          "reranking_model": {"type": "object"},
          "top_k": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3},
          "score_threshold": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.5}
        },
        "required": ["search_method"]
      }
    },
    "required": ["dataset_id", "query"]
  }
}
```

**3. dify_get_knowledge_base_details**
```json
{
  "name": "dify_get_knowledge_base_details",
  "title": "获取知识库详细信息",
  "description": "获取指定知识库的详细信息，包括文档统计、更新时间等",
  "inputSchema": {
    "type": "object",
    "properties": {
      "dataset_id": {"type": "string", "description": "知识库ID"},
      "include_documents": {"type": "boolean", "default": false, "description": "是否包含文档列表"}
    },
    "required": ["dataset_id"]
  }
}
```

#### Dify API集成规格

**Base URL**: `https://df.icgd.fun:6688/v1`
**认证方式**: Bearer Token (API Key)
**请求头要求**:
```
Authorization: Bearer {api_key}
Content-Type: application/json
```

**1. 知识库列表API**
- **Endpoint**: `GET /datasets`
- **Query Parameters**: `page`, `limit`, `keyword`
- **Response**: 分页的知识库列表

**2. 知识库搜索API**
- **Endpoint**: `POST /datasets/{dataset_id}/hit-testing`
- **Body**: 搜索参数和检索配置
- **Response**: 文档片段列表和相似度分数

**3. 知识库详情API**
- **Endpoint**: `GET /datasets/{dataset_id}`
- **Response**: 知识库详细信息和统计数据

### Configuration Changes

**1. config/dify_config.json** - 新增配置文件
```json
{
  "api_base_url": "https://df.icgd.fun:6688/v1",
  "api_key": "${DIFY_API_KEY}",
  "timeout_seconds": 30,
  "max_retries": 3,
  "retry_backoff_factor": 2,
  "retry_on_status": [429, 500, 502, 503, 504],
  "rate_limiting": {
    "requests_per_minute": 60,
    "burst_size": 10
  }
}
```

**2. Environment Variables** - 新增环境变量
- `DIFY_API_KEY`: Dify API密钥 (必需)
- `DIFY_API_BASE_URL`: API基础URL (可选，默认使用配置文件)
- `DIFY_TIMEOUT`: 请求超时时间 (可选)
- `DIFY_MAX_RETRIES`: 最大重试次数 (可选)

**3. 更新 config/security_config.json**
```json
{
  "rate_limiting": {
    "tool_specific_limits": {
      "dify_list_knowledge_bases": 30,
      "dify_search_knowledge_datasets": 60,
      "dify_get_knowledge_base_details": 30
    }
  }
}
```

## Implementation Sequence

### Phase 1: 基础设施搭建
1. **创建 src/client/dify_api_client.py**
   - 实现DifyAPIClient类
   - 集成aiohttp异步HTTP客户端
   - 实现认证、重试和错误处理机制
   - 添加请求/响应日志记录

2. **创建 config/dify_config.json**
   - 定义API配置模板
   - 设置默认重试和超时参数
   - 配置环境变量映射

3. **创建 src/registry/tools.json**
   - 注册3个MCP工具的元数据
   - 定义输入/输出Schema
   - 配置依赖关系和健康检查

### Phase 2: 服务实现
1. **实现 src/services/dify_knowledge/list_knowledge_bases.py**
   - DifyListKnowledgeBasesService类
   - DefaultStrategy: 基础列表检索
   - FilterStrategy: 支持关键词和标签筛选
   - 结果格式化和分页处理

2. **实现 src/services/dify_knowledge/search_knowledge_datasets.py**
   - DifySearchKnowledgeDatasetsService类
   - SemanticSearchStrategy: 语义搜索策略
   - HybridSearchStrategy: 混合搜索策略
   - 检索结果排序和相似度处理

3. **实现 src/services/dify_knowledge/get_knowledge_base_details.py**
   - DifyGetKnowledgeBaseDetailsService类
   - BasicDetailsStrategy: 基础信息获取
   - DetailedStrategy: 包含文档列表的详细信息
   - 数据统计和格式化

### Phase 3: 集成测试和优化
1. **错误处理集成**
   - 集成现有MCPErrorHandler
   - 实现Dify API特定错误码映射
   - 添加网络异常和API限制处理

2. **配置管理优化**
   - 环境变量覆盖机制
   - 配置验证和默认值处理
   - 敏感信息保护

3. **性能优化**
   - HTTP连接池配置
   - 请求并发控制
   - 缓存机制 (可选)

## Validation Plan

### Unit Tests
- **DifyAPIClient测试**:
  - 认证机制正确性
  - 重试逻辑验证
  - 超时处理测试
  - 错误响应处理

- **服务类测试**:
  - 输入参数验证
  - 策略执行逻辑
  - 结果格式转换
  - 异常处理覆盖

### Integration Tests
- **MCP协议合规性**:
  - tools/list返回正确工具列表
  - tools/call参数验证
  - ToolResult格式符合MCP 2025-06-18规范
  - 错误响应符合JSON-RPC 2.0标准

- **Dify API集成**:
  - 实际API调用成功率
  - 认证和授权正确性
  - 数据格式转换准确性
  - 重试机制有效性

### Business Logic Verification
- **功能完整性**:
  - 知识库列表检索正确
  - 语义搜索返回相关结果
  - 知识库详情信息完整
  - 筛选和分页功能正常

- **错误场景处理**:
  - API认证失败处理
  - 网络连接异常恢复
  - 无效参数错误提示
  - 速率限制优雅处理

## 详细实现规范

### 1. DifyAPIClient 设计规范

```python
class DifyAPIClient:
    """统一的Dify API客户端"""
    
    def __init__(self, config: Dict[str, Any]):
        self.base_url = config['api_base_url']
        self.api_key = config['api_key']
        self.timeout = config.get('timeout_seconds', 30)
        self.max_retries = config.get('max_retries', 3)
        self.retry_backoff = config.get('retry_backoff_factor', 2)
        self.session: Optional[aiohttp.ClientSession] = None
        self.logger = logging.getLogger('dify.api_client')
    
    async def list_datasets(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """获取知识库列表"""
        
    async def search_dataset(self, dataset_id: str, query_params: Dict[str, Any]) -> Dict[str, Any]:
        """搜索知识库内容"""
        
    async def get_dataset_details(self, dataset_id: str, include_docs: bool = False) -> Dict[str, Any]:
        """获取知识库详情"""
        
    async def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """统一的API请求方法，包含重试和错误处理"""
```

### 2. 服务基类使用规范

每个服务都必须继承BaseService并遵循以下模式:

```python
from src.services.base.service_enhanced import BaseService, BaseStrategy, ServiceResponse

class DifyServiceStrategy(BaseStrategy):
    def __init__(self, api_client: DifyAPIClient):
        super().__init__("default", "Default Dify API strategy")
        self.api_client = api_client
    
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        try:
            # 1. 参数预处理
            # 2. 调用Dify API
            # 3. 结果处理和格式化
            # 4. 返回ServiceResponse.success()
        except Exception as e:
            return ServiceResponse.error(f"执行失败: {str(e)}")

class DifyService(BaseService):
    def _initialize_strategies(self) -> None:
        api_client = DifyAPIClient(self.config.get('dify_config', {}))
        self.register_strategy(DifyServiceStrategy(api_client))
```

### 3. 注册表配置规范

src/registry/tools.json:
```json
{
  "version": "2.0",
  "metadata": {"protocol_version": "2025-06-18"},
  "services": {
    "dify_list_knowledge_bases": {
      "name": "dify_list_knowledge_bases",
      "title": "获取Dify知识库列表",
      "description": "检索用户可访问的知识库列表，支持关键词筛选和标签过滤",
      "version": "1.0.0",
      "category": "specialized",
      "endpoint": "src.services.dify_knowledge.list_knowledge_bases:DifyListKnowledgeBasesService",
      "strategies": [
        {"name": "default", "description": "基础列表检索", "default": true},
        {"name": "filtered", "description": "支持筛选的列表检索", "default": false}
      ],
      "schema": {
        "type": "object",
        "properties": {
          "keyword": {"type": "string"},
          "tags": {"type": "array", "items": {"type": "string"}},
          "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
          "offset": {"type": "integer", "minimum": 0, "default": 0}
        },
        "required": []
      },
      "output_schema": {
        "type": "object",
        "properties": {
          "datasets": {"type": "array"},
          "total": {"type": "integer"},
          "has_more": {"type": "boolean"}
        }
      },
      "dependencies": [],
      "health_check": "/datasets",
      "metrics": "/metrics"
    }
  },
  "global_config": {
    "timeout_seconds": 30,
    "max_retries": 3,
    "circuit_breaker": {
      "failure_threshold": 5,
      "reset_timeout_seconds": 60
    }
  }
}
```

### 4. 错误处理规范

所有服务必须使用统一的错误处理:

```python
from src.protocol.error_handling import mcp_error_handler, ToolExecutionError

class DifyAPIError(Exception):
    """Dify API特定错误"""
    pass

# 错误码映射
DIFY_ERROR_MAPPING = {
    401: "API认证失败，请检查API密钥",
    403: "访问权限不足",
    404: "知识库不存在",
    429: "请求频率超限，请稍后重试",
    500: "Dify服务内部错误"
}
```

### 5. 配置管理规范

支持环境变量覆盖和验证:

```python
import os
from typing import Dict, Any

def load_dify_config() -> Dict[str, Any]:
    """加载Dify配置，支持环境变量覆盖"""
    config = {
        "api_base_url": os.getenv("DIFY_API_BASE_URL", "https://df.icgd.fun:6688/v1"),
        "api_key": os.getenv("DIFY_API_KEY"),
        "timeout_seconds": int(os.getenv("DIFY_TIMEOUT", "30")),
        "max_retries": int(os.getenv("DIFY_MAX_RETRIES", "3"))
    }
    
    # 验证必需配置
    if not config["api_key"]:
        raise ConfigurationError("DIFY_API_KEY环境变量未设置")
    
    return config
```

### 6. 结果格式标准

所有工具必须返回符合MCP 2025-06-18规范的ToolResult:

```python
# 成功结果示例
{
  "content": [
    {
      "type": "text", 
      "text": "{\"datasets\": [...], \"total\": 5, \"has_more\": false}"
    }
  ],
  "isError": false,
  "_meta": {
    "execution_time_ms": 150,
    "strategy_used": "default",
    "api_calls": 1,
    "cached": false
  }
}

# 错误结果示例  
{
  "content": [
    {
      "type": "text",
      "text": "知识库搜索失败: API认证失败，请检查API密钥"
    }
  ],
  "isError": true,
  "_meta": {
    "error_code": "AUTHENTICATION_ERROR",
    "strategy_used": "default",
    "retry_count": 3
  }
}
```

## 实施检查清单

### 开发阶段
- [ ] 创建DifyAPIClient并实现基础HTTP功能
- [ ] 实现3个MCP工具服务类
- [ ] 配置tools.json注册表
- [ ] 添加配置文件和环境变量支持
- [ ] 集成现有错误处理框架
- [ ] 实现重试和超时机制

### 测试阶段  
- [ ] 单元测试覆盖所有核心功能
- [ ] 集成测试验证MCP协议合规性
- [ ] 端到端测试验证Dify API集成
- [ ] 错误场景测试 (网络异常、API错误等)
- [ ] 性能测试 (并发、超时、重试)

### 部署阶段
- [ ] 配置生产环境API密钥
- [ ] 设置适当的速率限制
- [ ] 启用安全日志记录
- [ ] 配置监控和告警
- [ ] 验证CORS和安全头配置

这个技术规范为Dify知识库MCP集成提供了完整的实施蓝图，严格遵循现有架构模式和SOLID设计原则，可直接用于代码生成和实施。