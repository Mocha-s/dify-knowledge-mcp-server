# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Common Commands

### Development
- `npm run dev` - Start development server with file watching (uses tsx)
- `npm run build` - Compile TypeScript to JavaScript in dist/ directory
- `npm start` - Start production server with stdio transport
- `npm run start:http` - Start HTTP server on 127.0.0.1:3000
- `npm run start:http:external` - Start HTTP server on 0.0.0.0:8080 for external access

### Code Quality
- `npm test` - Run Jest tests
- `npm run lint` - Run ESLint on src/ directory
- `npm run format` - Format code with Prettier

### CLI Usage
- `node dist/index.js` - stdio transport (default)
- `node dist/index.js --http` - HTTP transport on default host/port
- `node dist/index.js --http --host 0.0.0.0 --port 8080` - Custom HTTP config

## Architecture Overview

This is a Model Context Protocol (MCP) server that provides Dify Knowledge Base integration using the official TypeScript SDK v1.17.4. The architecture follows a layered approach:

```
DifyKnowledgeMcpServer (Main Server Class)
├── McpServer (Official SDK - @modelcontextprotocol/sdk)
│   ├── Tool Registration (registerTool with Zod schemas)
│   └── Transport Layer (stdio/StreamableHTTP)
├── DifyKnowledgeTools (Business Logic Layer)
│   └── Tool implementations with standardized response format
└── DifyApiClient (API Integration Layer)
    └── HTTP client for Dify API calls with fetch()
```

### Key Components

**Main Server (`src/index.ts`)**:
- `DifyKnowledgeMcpServer` class orchestrates the entire server
- Supports both stdio and HTTP transports
- HTTP transport includes CORS, session management, and health checks
- Tool registration uses Zod schemas for input validation

**Business Logic (`src/tools/index.ts`)**:
- `DifyKnowledgeTools` contains all tool implementations
- Standardized response format: `{ success: boolean, message: string, data: any }`
- Error handling with try/catch and meaningful error messages

**API Client (`src/client/dify-api.ts`)**:
- `DifyApiClient` handles all Dify API interactions
- Uses native fetch() with AbortSignal for timeouts
- TypeScript interfaces for response types
- Bearer token authentication

**Configuration (`src/config/index.ts`)**:
- Environment variable management with dotenv
- Default values for all configuration options
- Validation for required settings

## Available MCP Tools

The server exposes 8 tools for Dify Knowledge Base operations:

1. `dify_list_knowledge_bases` - List available knowledge bases
2. `dify_show_knowledge_base` - Get knowledge base details
3. `dify_list_documents_bases` - List documents in a knowledge base  
4. `dify_show_document_details` - Get document details
5. `dify_search_knowledge_base` - Semantic search within knowledge base
6. `dify_get_document_segments` - Get segments of a specific document
7. `dify_get_child_segments` - Get child segments of a document segment
8. `dify_get_segment_detail` - Get detailed information about a specific segment

## Environment Configuration

Required:
- `DIFY_API_KEY` - Dify API authentication key

Optional with defaults:
- `DIFY_API_BASE_URL` (https://api.dify.ai/v1)
- `DIFY_TIMEOUT` (30000ms)
- `DIFY_MAX_RETRIES` (3)
- `MCP_HOST` (127.0.0.1)
- `MCP_PORT` (3000)
- `MCP_LOG_LEVEL` (INFO)
- `MCP_ALLOWED_ORIGINS` (*)

## Transport Protocols

**stdio** (Default): Standard input/output for direct MCP client connections
**HTTP**: REST-like HTTP endpoints with session management:
- `POST /mcp` - MCP requests 
- `GET /mcp` - Server-sent events for notifications
- `DELETE /mcp` - Session termination
- `GET /health` - Health check endpoint

## Development Notes

- Built with ES modules (`"type": "module"`)
- TypeScript 5.5+ with strict mode enabled
- Uses official MCP SDK patterns and conventions
- All API responses follow consistent success/error format
- HTTP transport includes comprehensive logging and CORS support
- Session management for HTTP connections with cleanup on close
- DNS rebinding protection disabled for LAN access (security trade-off for local network usage)