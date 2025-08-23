/**
 * MCP Server with TypeScript SDK Integration
 * 整合官方SDK标准与现有四层架构优势
 */

import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';
import { z } from 'zod';
import { config } from './config/index.js';
import { DifyKnowledgeTools } from './tools/index.js';

export class DifyKnowledgeMcpServer {
  private mcpServer: McpServer;
  private difyTools: DifyKnowledgeTools;

  constructor() {
    // 创建官方SDK标准的McpServer
    this.mcpServer = new McpServer(
      {
        name: 'dify-knowledge-mcp-server',
        version: '2.0.0'
      },
      {
        capabilities: {
          tools: {}
        }
      }
    );

    // 初始化Dify知识库工具集
    this.difyTools = new DifyKnowledgeTools();
    
    this.registerTools();
  }

  private registerTools(): void {
    // 注册知识库列表工具
    this.mcpServer.registerTool(
      'dify_list_knowledge_bases',
      {
        title: 'List Knowledge Bases',
        description: 'List all available knowledge bases in Dify',
        inputSchema: {
          limit: z.number().optional().describe('Maximum number of results')
        }
      },
      async ({ limit }) => {
        const result = await this.difyTools.listKnowledgeBases({ limit });
        return {
          content: [{
            type: 'text' as const,
            text: JSON.stringify(result, null, 2)
          }]
        };
      }
    );

    // 注册知识库搜索工具
    this.mcpServer.registerTool(
      'dify_search_knowledge_base',
      {
        title: 'Search Knowledge Base',
        description: 'Search documents in a specific knowledge base with advanced options',
        inputSchema: {
          knowledge_base_id: z.string().describe('Knowledge base ID'),
          query: z.string().describe('Search query'),
          top_k: z.number().optional().describe('Number of results to return (default: 3)'),
          search_method: z.enum(['keyword_search', 'semantic_search', 'full_text_search', 'hybrid_search']).optional().describe('Search method (default: semantic_search)'),
          score_threshold: z.number().optional().describe('Minimum score threshold for results'),
          score_threshold_enabled: z.boolean().optional().describe('Enable score threshold filtering'),
          reranking_enable: z.boolean().optional().describe('Enable result reranking (default: true)')
        }
      },
      async ({ knowledge_base_id, query, top_k, search_method, score_threshold, score_threshold_enabled, reranking_enable }) => {
        const result = await this.difyTools.searchKnowledgeBase({
          knowledge_base_id,
          query,
          top_k,
          search_method,
          score_threshold,
          score_threshold_enabled,
          reranking_enable
        });
        return {
          content: [{
            type: 'text' as const,
            text: JSON.stringify(result, null, 2)
          }]
        };
      }
    );

    // 注册知识库详情工具
    this.mcpServer.registerTool(
      'dify_show_knowledge_base',
      {
        title: 'Show Knowledge Base Details',
        description: 'Get detailed information about a specific knowledge base',
        inputSchema: {
          knowledge_base_id: z.string().describe('Knowledge base ID')
        }
      },
      async ({ knowledge_base_id }) => {
        const result = await this.difyTools.showKnowledgeBase({ knowledge_base_id });
        return {
          content: [{
            type: 'text' as const,
            text: JSON.stringify(result, null, 2)
          }]
        };
      }
    );

    // 注册文档详情工具
    this.mcpServer.registerTool(
      'dify_show_document_details',
      {
        title: 'Show Document Details',
        description: 'Get detailed information about a specific document',
        inputSchema: {
          knowledge_base_id: z.string().describe('Knowledge base ID'),
          document_id: z.string().describe('Document ID')
        }
      },
      async ({ knowledge_base_id, document_id }) => {
        const result = await this.difyTools.showDocumentDetails({
          knowledge_base_id,
          document_id
        });
        return {
          content: [{
            type: 'text' as const,
            text: JSON.stringify(result, null, 2)
          }]
        };
      }
    );

    // 注册文档列表工具
    this.mcpServer.registerTool(
      'dify_list_documents_bases',
      {
        title: 'List Documents in Knowledge Base',
        description: 'List documents in a knowledge base',
        inputSchema: {
          knowledge_base_id: z.string().describe('Knowledge base ID'),
          limit: z.number().optional().describe('Maximum number of results')
        }
      },
      async ({ knowledge_base_id, limit }) => {
        const result = await this.difyTools.listDocuments({
          knowledge_base_id,
          limit
        });
        return {
          content: [{
            type: 'text' as const,
            text: JSON.stringify(result, null, 2)
          }]
        };
      }
    );

    // 注册文档分段查询工具
    this.mcpServer.registerTool(
      'dify_get_document_segments',
      {
        title: 'Get Document Segments',
        description: 'Get segments of a specific document',
        inputSchema: {
          dataset_id: z.string().describe('Dataset/Knowledge base ID'),
          document_id: z.string().describe('Document ID'),
          keyword: z.string().optional().describe('Search keyword'),
          status: z.string().optional().describe('Segment status (e.g., completed)'),
          page: z.number().optional().describe('Page number'),
          limit: z.number().optional().describe('Number of results per page (default 20, max 100)')
        }
      },
      async ({ dataset_id, document_id, keyword, status, page, limit }) => {
        const result = await this.difyTools.getDocumentSegments({
          dataset_id,
          document_id,
          keyword,
          status,
          page,
          limit
        });
        return {
          content: [{
            type: 'text' as const,
            text: JSON.stringify(result, null, 2)
          }]
        };
      }
    );

    // 注册子分段查询工具
    this.mcpServer.registerTool(
      'dify_get_child_segments',
      {
        title: 'Get Child Segments',
        description: 'Get child segments of a document segment',
        inputSchema: {
          dataset_id: z.string().describe('Dataset/Knowledge base ID'),
          document_id: z.string().describe('Document ID'),
          segment_id: z.string().describe('Segment ID'),
          keyword: z.string().optional().describe('Search keyword'),
          page: z.number().optional().describe('Page number (default 1)'),
          limit: z.number().optional().describe('Number of results per page (default 20, max 100)')
        }
      },
      async ({ dataset_id, document_id, segment_id, keyword, page, limit }) => {
        const result = await this.difyTools.getChildSegments({
          dataset_id,
          document_id,
          segment_id,
          keyword,
          page,
          limit
        });
        return {
          content: [{
            type: 'text' as const,
            text: JSON.stringify(result, null, 2)
          }]
        };
      }
    );

    // 注册分段详情查询工具
    this.mcpServer.registerTool(
      'dify_get_segment_detail',
      {
        title: 'Get Segment Detail',
        description: 'Get detailed information about a specific segment',
        inputSchema: {
          dataset_id: z.string().describe('Dataset/Knowledge base ID'),
          document_id: z.string().describe('Document ID'),
          segment_id: z.string().describe('Segment ID')
        }
      },
      async ({ dataset_id, document_id, segment_id }) => {
        const result = await this.difyTools.getSegmentDetail({
          dataset_id,
          document_id,
          segment_id
        });
        return {
          content: [{
            type: 'text' as const,
            text: JSON.stringify(result, null, 2)
          }]
        };
      }
    );
  }

  async startStdio(): Promise<void> {
    const transport = new StdioServerTransport();
    await this.mcpServer.connect(transport);
    console.log('Dify Knowledge MCP Server running on stdio');
  }

  async startHttp(host: string = '127.0.0.1', port: number = 3000): Promise<void> {
    const express = (await import('express')).default;
    const { randomUUID } = await import('node:crypto');
    
    const app = express();
    app.use(express.json());

    // Add CORS middleware
    app.use((req, res, next) => {
      res.header('Access-Control-Allow-Origin', '*');
      res.header('Access-Control-Allow-Methods', 'GET, POST, DELETE, OPTIONS');
      res.header('Access-Control-Allow-Headers', 'Content-Type, Accept, mcp-session-id');
      res.header('Access-Control-Expose-Headers', 'mcp-session-id');
      
      if (req.method === 'OPTIONS') {
        res.sendStatus(200);
        return;
      }
      next();
    });

    // Request logging middleware
    app.use((req, res, next) => {
      console.log(`[${new Date().toISOString()}] ${req.method} ${req.path}`);
      console.log('Headers:', JSON.stringify(req.headers, null, 2));
      if (req.body && Object.keys(req.body).length > 0) {
        console.log('Body:', JSON.stringify(req.body, null, 2));
      }
      next();
    });

    // Map to store transports by session ID
    const transports: { [sessionId: string]: StreamableHTTPServerTransport } = {};

    // Handle POST requests for client-to-server communication
    app.post('/mcp', async (req, res) => {
      try {
        console.log('📡 Received MCP request');
        
        // Check for existing session ID
        const sessionId = req.headers['mcp-session-id'] as string | undefined;
        let transport: StreamableHTTPServerTransport;

        if (sessionId && transports[sessionId]) {
          console.log(`♻️  Reusing existing session: ${sessionId}`);
          // Reuse existing transport
          transport = transports[sessionId];
        } else if (sessionId && !transports[sessionId]) {
          console.log(`🔄 Session ID provided but transport not found: ${sessionId}, recreating...`);
          // Session exists but transport was lost, recreate it
          transport = new StreamableHTTPServerTransport({
            sessionIdGenerator: () => sessionId, // Use existing session ID
            onsessioninitialized: (newSessionId) => {
              console.log(`✅ Session recreated: ${newSessionId}`);
              transports[newSessionId] = transport;
            },
            enableDnsRebindingProtection: false,
          });

          // Clean up transport when closed
          transport.onclose = () => {
            if (transport.sessionId) {
              console.log(`🧹 Cleaning up session: ${transport.sessionId}`);
              delete transports[transport.sessionId];
            }
          };

          // Connect to the MCP server
          await this.mcpServer.connect(transport);
          console.log('🔗 Transport reconnected to MCP server');
        } else if (!sessionId && this.isInitializeRequest(req.body)) {
          console.log('🆕 Creating new session for initialize request');
          // New initialization request
          transport = new StreamableHTTPServerTransport({
            sessionIdGenerator: () => randomUUID(),
            onsessioninitialized: (sessionId) => {
              console.log(`✅ Session initialized: ${sessionId}`);
              // Store the transport by session ID
              transports[sessionId] = transport;
            },
            enableDnsRebindingProtection: false,  // Allow all connections including LAN
            // Note: In production, consider enabling protection with specific allowed hosts
            // For LAN access (10.10.1.*), DNS rebinding protection is disabled
          });

          // Clean up transport when closed
          transport.onclose = () => {
            if (transport.sessionId) {
              console.log(`🧹 Cleaning up session: ${transport.sessionId}`);
              delete transports[transport.sessionId];
            }
          };

          // Connect to the MCP server
          await this.mcpServer.connect(transport);
          console.log('🔗 Transport connected to MCP server');
        } else {
          console.log(`❌ Invalid request - sessionId: ${sessionId}, method: ${req.body?.method}, available sessions: ${Object.keys(transports).join(', ')}`);
          // Invalid request
          res.status(400).json({
            jsonrpc: '2.0',
            error: {
              code: -32000,
              message: 'Bad Request: No valid session ID provided or session expired',
            },
            id: req.body?.id || null,
          });
          return;
        }

        console.log('🎯 Handling request via transport');
        // Handle the request
        await transport.handleRequest(req, res, req.body);
      } catch (error) {
        console.error('💥 Error handling MCP POST request:', error);
        if (!res.headersSent) {
          res.status(500).json({
            jsonrpc: '2.0',
            error: {
              code: -32603,
              message: 'Internal server error',
            },
            id: req.body?.id || null,
          });
        }
      }
    });

    // Reusable handler for GET and DELETE requests
    const handleSessionRequest = async (req: any, res: any) => {
      try {
        const sessionId = req.headers['mcp-session-id'] as string | undefined;
        console.log(`🔄 Session request - Method: ${req.method}, Session: ${sessionId}`);
        
        if (!sessionId || !transports[sessionId]) {
          console.log('❌ Invalid or missing session ID');
          res.status(400).send('Invalid or missing session ID');
          return;
        }
        
        const transport = transports[sessionId];
        console.log('📨 Delegating to transport handler');
        await transport.handleRequest(req, res);
      } catch (error) {
        console.error(`💥 Error handling ${req.method} session request:`, error);
        if (!res.headersSent) {
          res.status(500).send('Internal server error');
        }
      }
    };

    // Handle GET requests for server-to-client notifications via SSE
    app.get('/mcp', handleSessionRequest);

    // Handle DELETE requests for session termination
    app.delete('/mcp', handleSessionRequest);

    // Health check endpoint
    app.get('/health', (req, res) => {
      res.json({ 
        status: 'healthy', 
        server: 'dify-knowledge-mcp-server',
        version: '2.0.0',
        timestamp: new Date().toISOString(),
        activeSessions: Object.keys(transports).length
      });
    });

    // 404 handler
    app.use((req, res) => {
      console.log(`❓ 404 - Path not found: ${req.method} ${req.path}`);
      res.status(404).json({
        error: 'Not Found',
        message: `Path ${req.path} not found. Available endpoints: POST/GET/DELETE /mcp, GET /health`
      });
    });

    app.listen(port, host, () => {
      console.log(`🚀 Dify Knowledge MCP Server running on HTTP ${host}:${port}`);
      console.log(`📍 Available endpoints:`);
      console.log(`   POST/GET/DELETE http://${host}:${port}/mcp`);
      console.log(`   GET http://${host}:${port}/health`);
      console.log(`🔧 CORS enabled for all origins`);
      console.log(`⚡ Ready to accept connections...`);
    });
  }

  private isInitializeRequest(body: any): boolean {
    return body?.method === 'initialize';
  }
}

// CLI entry point
if (import.meta.url === `file://${process.argv[1]}`) {
  const server = new DifyKnowledgeMcpServer();
  
  if (process.argv.includes('--http')) {
    const hostIndex = process.argv.indexOf('--host');
    const portIndex = process.argv.indexOf('--port');
    
    const host = hostIndex !== -1 ? process.argv[hostIndex + 1] : '127.0.0.1';
    const port = portIndex !== -1 ? parseInt(process.argv[portIndex + 1]) : 3000;
    
    await server.startHttp(host, port);
  } else {
    await server.startStdio();
  }
}