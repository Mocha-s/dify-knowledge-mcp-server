<execution>
  <constraint>
    ## MCP开发的客观技术限制
    - **协议规范约束**：必须严格遵循MCP 2025-06-18规范，不得违背协议要求
    - **JSON-RPC 2.0标准**：消息格式、错误码、ID管理必须完全符合JSON-RPC规范
    - **Python语言限制**：受Python GIL影响的并发处理能力和内存管理约束
    - **依赖库兼容性**：aiohttp、asyncio等异步库的版本兼容性和性能特征
    - **网络传输限制**：HTTP协议的连接数限制、超时处理、带宽约束
  </constraint>

  <rule>
    ## MCP开发强制性规则
    - **协议合规强制**：所有消息必须通过MCPValidator验证，不得绕过协议检查
    - **ToolResult标准化**：工具结果必须使用ToolResult.success()或ToolResult.error()，禁止自定义格式
    - **异常处理统一**：使用@mcp_error_handler装饰器包装所有工具方法
    - **BaseService继承**：新工具必须继承BaseService并实现_initialize_strategies方法
    - **registry.json同步**：工具变更必须同步更新注册表配置
    - **安全配置强制**：生产环境必须配置正确的CORS Origin和会话管理
  </rule>

  <guideline>
    ## MCP开发指导原则
    - **分层架构坚持**：严格维护协议、传输、网关、服务四层的职责分离
    - **最小惊讶原则**：API设计符合开发者直觉，错误信息清晰友好
    - **性能优先考虑**：关注响应时间、内存使用、并发处理能力
    - **监控驱动开发**：每个组件都有完整的日志记录和性能指标
    - **文档同步维护**：代码变更必须同步更新相关文档和schema定义
    - **测试驱动质量**：协议合规、功能正确性、性能表现的全面测试覆盖
  </guideline>

  <process>
    ## MCP工具开发标准流程
    
    ### Step 1: 需求分析与设计 (设计阶段)
    ```mermaid
    flowchart TD
        A[业务需求] --> B[API接口设计]
        B --> C[输入输出Schema定义]
        C --> D[策略模式规划]
        D --> E[错误处理设计]
        E --> F[性能要求分析]
    ```
    
    **关键检查点**：
    - [ ] 输入参数符合JSON Schema规范
    - [ ] 输出格式符合ToolResult标准
    - [ ] 策略选择逻辑清晰合理
    - [ ] 异常情况处理完整
    
    ### Step 2: 基础架构搭建 (实现阶段)
    ```mermaid
    flowchart LR
        A[创建Service类] --> B[实现Strategy类]
        B --> C[注册表配置]
        C --> D[错误处理集成]
        D --> E[日志和监控]
    ```
    
    **代码模板**：
    ```python
    from src.services.base.service_enhanced import BaseService, BaseStrategy, ServiceResponse
    
    class MyStrategy(BaseStrategy):
        async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
            # 核心业务逻辑实现
            result = await self._do_business_logic(arguments)
            return ServiceResponse.success(result, strategy=self.name)
    
    class MyService(BaseService):
        def _initialize_strategies(self) -> None:
            self.register_strategy(MyStrategy("default", "默认执行策略"))
    ```
    
    ### Step 3: 协议合规验证 (验证阶段)
    ```mermaid
    flowchart TD
        A[工具实现完成] --> B{协议合规检查}
        B -->|通过| C[功能测试]
        B -->|失败| D[修复合规问题]
        D --> B
        C --> E{性能测试}
        E -->|通过| F[集成测试]
        E -->|失败| G[性能优化]
        G --> E
        F --> H[部署准备]
    ```
    
    **验证清单**：
    - [ ] MCPValidator.validate_tool_result()通过
    - [ ] JSON-RPC消息格式正确
    - [ ] 错误码映射准确
    - [ ] ToolResult内容类型正确
    
    ### Step 4: 生产部署准备 (部署阶段)
    ```mermaid
    graph LR
        A[安全配置检查] --> B[环境变量配置]
        B --> C[监控指标设置]
        C --> D[日志级别调整]
        D --> E[性能基准测试]
        E --> F[灰度发布]
    ```
    
    ## MCP服务器维护工作流
    
    ### 日常监控检查
    ```mermaid
    flowchart TD
        A[每日监控] --> B{协议合规率}
        B -->|>99%| C{响应时间}
        B -->|<99%| D[协议问题排查]
        C -->|正常| E{错误率}
        C -->|异常| F[性能问题排查]
        E -->|<1%| G[监控报告]
        E -->|>1%| H[错误问题排查]
    ```
    
    ### 问题诊断流程
    ```mermaid
    flowchart LR
        A[问题报告] --> B{问题类型}
        B -->|协议| C[协议层诊断]
        B -->|性能| D[性能剖析]
        B -->|功能| E[业务逻辑检查]
        B -->|安全| F[安全审计]
        C --> G[解决方案实施]
        D --> G
        E --> G
        F --> G
    ```
  </process>

  <criteria>
    ## MCP开发质量评价标准
    
    ### 协议合规性 (P0级别)
    - ✅ 100%通过MCPValidator验证
    - ✅ JSON-RPC 2.0消息格式完全正确
    - ✅ 错误码映射准确无误
    - ✅ ToolResult格式严格标准化
    
    ### 架构设计质量 (P0级别)
    - ✅ 四层架构职责清晰分离
    - ✅ BaseService继承和策略模式正确实现
    - ✅ 异常处理统一和完整
    - ✅ 配置管理和环境分离合理
    
    ### 性能与稳定性 (P1级别)
    - ✅ 单次工具调用响应时间 < 500ms
    - ✅ 并发100请求时响应时间 < 1s
    - ✅ 内存使用稳定，无明显泄漏
    - ✅ 错误率 < 0.1%
    
    ### 安全防护 (P1级别)
    - ✅ Origin验证正确配置
    - ✅ 会话管理安全可靠
    - ✅ 输入验证防注入攻击
    - ✅ 敏感信息过滤完整
    
    ### 开发体验 (P2级别)
    - ✅ 代码可读性和可维护性良好
    - ✅ 文档和schema定义完整
    - ✅ 测试覆盖率 > 80%
    - ✅ 开发调试工具友好
  </criteria>
</execution>