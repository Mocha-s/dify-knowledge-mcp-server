# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **Dify Knowledge MCP Server** - an enterprise-grade Model Context Protocol (MCP) 2025-06-18 compliant server framework designed for building tools, memory, retrieval, and automation services. The codebase follows SOLID principles with a layered architecture optimized for extensibility and security.

## Architecture

The codebase implements a **four-layer architecture**:

```
Protocol Layer → Transport Layer → Gateway Layer → Services Layer
```

### Core Components

- **Protocol Layer** (`src/protocol/`): MCP 2025-06-18 compliance, JSON-RPC message handling, and standardized error processing
- **Transport Layer** (`src/transport/`): Streamable HTTP implementation with security middleware, session management, and CORS
- **Services Layer** (`src/services/`): Strategy pattern-based service implementations with unified result formatting
- **Configuration** (`config/`): Security templates and runtime configuration

### Key Design Patterns

- **Strategy Pattern**: Services support multiple execution strategies through `BaseStrategy` implementations
- **Registry-Driven**: Tool/service discovery and configuration through JSON registries  
- **Decorator Pattern**: `@mcp_error_handler` for unified exception handling across services

### Gateway Layer

- **Tool Manager** (`src/gateway/tool_manager.py`): Central orchestration of tool execution, strategy selection, and result formatting
- **Registry Manager** (`src/registry/registry_manager.py`): Dynamic loading and validation of tool configurations from JSON registries

## MCP Protocol Implementation

This server implements **MCP 2025-06-18 specification** with:

- **Protocol Version Negotiation**: Automatic version compatibility handling
- **Standard JSON-RPC 2.0**: Complete request/response/notification message formatting
- **Tool Result Standardization**: MCP-compliant `ToolResult` format with content types (text/image/resource)
- **Error Code Mapping**: JSON-RPC standard error codes with MCP-specific extensions

### Tool Result Format

All tools must return MCP-compliant results:

```json
{
  "content": [{"type": "text", "text": "result"}],
  "isError": false,
  "_meta": {
    "execution_time_ms": 150,
    "strategy_used": "default"
  }
}
```

## Development Workflow

### Adding New Services

1. **Register in JSON**: Add service metadata to registry (when `src/registry/tools.json` exists)
2. **Implement BaseService**: Extend `BaseService` from `src/services/base/service_enhanced.py`
3. **Define Strategies**: Implement one or more `BaseStrategy` subclasses
4. **Schema Definition**: Provide input/output JSON schemas for validation

### Service Implementation Pattern

```python
from src.services.base.service_enhanced import BaseService, BaseStrategy, ServiceResponse

class MyStrategy(BaseStrategy):
    async def execute(self, arguments: Dict[str, Any], context: Dict[str, Any]) -> ServiceResponse:
        # Implementation here
        return ServiceResponse.success(data=result)

class MyService(BaseService):
    def _initialize_strategies(self) -> None:
        self.register_strategy(MyStrategy())
```

## Security Model

### Multi-Layer Security

1. **Origin Validation**: DNS rebinding attack prevention with configurable whitelists
2. **Session Management**: JWT-based stateless sessions with traditional session fallback
3. **Rate Limiting**: Token bucket algorithm with per-client and per-tool limits
4. **Security Headers**: Comprehensive browser security policy headers

### Security Configuration

Security settings are managed through `config/security_config.json` with environment variable overrides:

- `MCP_ALLOWED_ORIGINS`: Comma-separated CORS origins
- `MCP_SESSION_SECRET`: JWT signing secret
- `MCP_RATE_LIMIT_RPM`: Requests per minute limit

## Error Handling

### Standardized Error Processing

- **Automatic Exception Mapping**: Python exceptions automatically map to JSON-RPC error codes
- **Sensitive Information Filtering**: Production mode hides technical details from users
- **Structured Error Responses**: Consistent error format with codes, messages, and metadata

### Error Codes

- `-32700` to `-32603`: JSON-RPC 2.0 standard errors
- `-32002`: Resource not found (MCP-specific)
- `-32000`: Tool execution error (MCP-specific)
- `-32010` to `-32017`: Application-layer errors (auth, rate limiting, validation, etc.)

## Configuration Management

### Environment-Based Configuration

The system supports environment-specific configurations:

- **Development**: Relaxed security, localhost allowed, verbose errors
- **Production**: Strict security, HTTPS required, filtered error messages
- **Testing**: High rate limits, short session timeouts

### Key Environment Variables

- `MCP_HOST`, `MCP_PORT`: Server binding configuration
- `MCP_SESSION_TIMEOUT`: Session timeout in minutes
- `MCP_STRICT_SCHEMA`: Enable strict output schema filtering
- `MCP_LOG_LEVEL`: Logging verbosity

## Code Quality Standards

### SOLID Principles Application

- **Single Responsibility**: Each module handles one concern (protocol, transport, security, services)
- **Open/Closed**: New services added through registration without core modification
- **Liskov Substitution**: All service implementations are interchangeable through unified interfaces
- **Interface Segregation**: Strategy interfaces are focused and lightweight
- **Dependency Inversion**: Dependencies on abstractions (configs, interfaces) not concretions

### Design Principles

- **KISS**: Clear layering and single-purpose modules
- **YAGNI**: Core MCP functionality first, advanced features optional
- **DRY**: Unified base classes eliminate repetitive service implementation

## Testing Considerations

When writing tests, focus on:

- **Protocol Compliance**: Verify JSON-RPC 2.0 and MCP 2025-06-18 format adherence
- **Security Validation**: Test Origin validation, rate limiting, and session management
- **Service Contract**: Verify `BaseService` implementations return proper `ToolResult` format
- **Error Handling**: Test exception-to-error-code mapping and sensitive information filtering

## Important Implementation Notes

- All new services MUST extend `BaseService` and implement `_initialize_strategies()`
- Tool results MUST use `ToolResult.success()` or `ToolResult.error()` for MCP compliance
- Security middleware is applied at the transport layer, not service layer
- Configuration changes require server restart (stateless design)
- Session management is transport-agnostic (supports both HTTP and future transports)

This codebase prioritizes production readiness, security, and extensibility while maintaining strict MCP protocol compliance.

## Development Commands

### Server Execution

**Development Server:**
```bash
python run_server_http.py
```
- Starts development server on localhost:8000
- Debug mode enabled with verbose logging
- CORS allows all origins
- Automatic reloading enabled

**Production Server:**
```bash
python run_server_production.py [--host HOST] [--port PORT] [--log-level LEVEL]
```
- Starts production server with strict security
- Requires explicit CORS origin configuration
- Structured logging with file rotation
- Graceful shutdown handling

### Testing

**Quick Development Tests:**
```bash
python tests/run_tests.py fast
```

**Full Test Suite:**
```bash
python tests/run_tests.py
```

**Test Categories:**
```bash
python tests/run_tests.py unit           # Unit tests only
python tests/run_tests.py integration    # Integration tests only  
python tests/run_tests.py critical       # Critical path tests
python tests/run_tests.py coverage       # With coverage reporting
```

**Specific Test Modules:**
```bash
python tests/run_tests.py compliance     # MCP protocol compliance
python tests/run_tests.py api-client     # API client functionality
python tests/run_tests.py services       # Service layer logic
```

**Direct Pytest:**
```bash
pytest tests/ -v                         # All tests verbose
pytest tests/test_dify_api_client.py -v  # Specific test file
pytest tests/ -m "unit" -v               # Unit tests only
```

### Dependencies

**Install Requirements:**
```bash
pip install -r requirements.txt
```

**Install Test Dependencies:**
```bash
pip install -r tests/requirements-test.txt
```

### Environment Setup

**Required Environment Variables:**
```bash
export DIFY_API_KEY="your-dify-api-key"
export DIFY_API_BASE_URL="https://api.dify.ai/v1"  # Optional
```

**Optional Configuration:**
```bash
export MCP_HOST="127.0.0.1"              # Server host
export MCP_PORT="8000"                   # Server port  
export MCP_LOG_LEVEL="DEBUG"             # Log level
export MCP_ALLOWED_ORIGINS="*"           # CORS origins
export DIFY_TIMEOUT="30"                 # API timeout
export DIFY_MAX_RETRIES="3"              # API retry count
```

### Verification

**Implementation Verification:**
```bash
python test_implementation.py
```
- Validates service initialization
- Tests MCP protocol compliance  
- Verifies configuration loading
- Checks error handling

**Integration Testing:**
```bash
DIFY_API_KEY="test-api-key" python test_integration.py
```
- End-to-end service testing
- Real API interaction simulation
- Tool execution validation

### Code Quality

**Available Tools (from requirements.txt):**
```bash
black src/ tests/                       # Code formatting
flake8 src/ tests/                      # Linting  
mypy src/                               # Type checking
```

### Docker Deployment

**Build and Run:**
```bash
docker-compose up --build                # Build and start all services
docker-compose up -d                     # Run in background
docker-compose logs -f mcp-server        # View logs
```