# Dify Knowledge MCP Server v2.0

[![MCP Compatible](https://img.shields.io/badge/MCP-2025--06--18-blue)](https://modelcontextprotocol.io)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.5+-blue)](https://www.typescriptlang.org/)
[![Official SDK](https://img.shields.io/badge/Official%20SDK-1.17.4-green)](https://github.com/modelcontextprotocol/typescript-sdk)

Enterprise-grade MCP server for Dify Knowledge Base integration, built with the official TypeScript SDK and following MCP 2025-06-18 standards.

## 🚀 Features

- **Official SDK Integration**: Built with `@modelcontextprotocol/sdk` v1.17.4
- **Full MCP 2025-06-18 Compliance**: Standard JSON-RPC 2.0 and tool result formats
- **Dify Knowledge Base Access**: Complete CRUD operations for knowledge bases and documents
- **Multiple Transport Support**: stdio, HTTP (Streamable HTTP protocol)
- **Type-Safe**: Full TypeScript implementation with Zod schema validation
- **Production Ready**: Comprehensive error handling and logging

## 📦 Installation

```bash
# Install dependencies
npm install

# Build the project
npm run build

# Start development server
npm run dev
```

## 🔧 Configuration

Set the following environment variables:

```bash
# Required
export DIFY_API_KEY="your-dify-api-key"

# Optional
export DIFY_API_BASE_URL="https://api.dify.ai/v1"  # Default Dify API endpoint
export DIFY_TIMEOUT="30000"                       # API timeout in milliseconds
export DIFY_MAX_RETRIES="3"                       # Max retry attempts

# Server configuration
export MCP_HOST="127.0.0.1"                       # Server host
export MCP_PORT="3000"                            # Server port
export MCP_LOG_LEVEL="INFO"                       # Logging level
export MCP_ALLOWED_ORIGINS="*"                    # CORS origins
```

## 🎯 Available Tools

### Knowledge Base Management

#### `dify_list_knowledge_bases`
List all available knowledge bases
- **Parameters**: `limit` (optional) - Maximum number of results
- **Returns**: Array of knowledge bases with metadata

#### `dify_show_knowledge_base`
Get detailed information about a specific knowledge base
- **Parameters**: `knowledge_base_id` (required) - Knowledge base ID
- **Returns**: Knowledge base details and statistics

### Document Management

#### `dify_list_documents`
List documents in a knowledge base
- **Parameters**: 
  - `knowledge_base_id` (required) - Knowledge base ID
  - `limit` (optional) - Maximum number of results
- **Returns**: Array of documents with metadata

#### `dify_show_document_details`
Get detailed information about a specific document
- **Parameters**:
  - `knowledge_base_id` (required) - Knowledge base ID
  - `document_id` (required) - Document ID
- **Returns**: Document details and statistics

### Search & Retrieval

#### `dify_search_knowledge_base`
Search documents in a knowledge base using semantic search
- **Parameters**:
  - `knowledge_base_id` (required) - Knowledge base ID
  - `query` (required) - Search query
  - `top_k` (optional) - Number of results to return
- **Returns**: Ranked search results with relevance scores

## 🚦 Usage

### stdio Transport (Default)

```bash
# Start server with stdio transport
npm start

# Or using Node.js directly
node dist/index.js
```

### HTTP Transport

```bash
# Start server with HTTP transport on default host (127.0.0.1:3000)
npm run start:http

# Start server with external access (0.0.0.0:8080)
npm run start:http:external

# Or using Node.js directly with custom parameters
node dist/index.js --http --host 0.0.0.0 --port 8080

# Using npm with -- separator (alternative method)
npm start -- --http --host 0.0.0.0 --port 8080
```

### Example MCP Client Integration

```typescript
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

const client = new Client({
  name: 'dify-knowledge-client',
  version: '1.0.0'
});

const transport = new StdioClientTransport({
  command: 'node',
  args: ['dist/index.js']
});

await client.connect(transport);

// List knowledge bases
const knowledgeBases = await client.callTool({
  name: 'dify_list_knowledge_bases',
  arguments: { limit: 10 }
});

// Search knowledge base
const searchResults = await client.callTool({
  name: 'dify_search_knowledge_base',
  arguments: {
    knowledge_base_id: 'kb-123',
    query: 'machine learning basics',
    top_k: 5
  }
});
```

## 🏗️ Architecture

This server follows the official MCP TypeScript SDK architecture:

```
McpServer (Official SDK)
├── Tool Registration (registerTool)
├── Transport Layer (stdio/HTTP)
├── Business Logic (DifyKnowledgeTools)
└── API Client (DifyApiClient)
```

### Key Components

- **`McpServer`**: Official SDK server instance with tool registration
- **`DifyKnowledgeTools`**: Business logic and tool implementations
- **`DifyApiClient`**: HTTP client for Dify API integration
- **Transport Layer**: Multiple transport protocols support

## 🧪 Testing

```bash
# Run tests
npm test

# Run linting
npm run lint

# Format code
npm run format
```

## 📋 Migration from v1.x

This v2.0 release migrates from custom Python implementation to the official TypeScript SDK:

### What's New
- ✅ Official `@modelcontextprotocol/sdk` integration
- ✅ TypeScript with full type safety
- ✅ Zod schema validation
- ✅ Standard MCP tool result format
- ✅ Streamable HTTP transport support

### Breaking Changes
- 🔄 Changed from Python to TypeScript/Node.js
- 🔄 Tool names remain the same but follow camelCase convention
- 🔄 Configuration moved from JSON files to environment variables
- 🔄 Response format standardized to MCP specifications

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes with tests
4. Submit a pull request

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

## 🔗 Links

- [Model Context Protocol](https://modelcontextprotocol.io)
- [MCP TypeScript SDK](https://github.com/modelcontextprotocol/typescript-sdk)
- [Dify API Documentation](https://docs.dify.ai/api)