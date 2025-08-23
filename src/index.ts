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
        title: '列出知识库',
        description: '获取 Dify 平台中所有可用的知识库列表，支持分页查询，返回知识库基本信息包括名称、描述、文档数量等',
        inputSchema: {
          limit: z.number().optional().describe('返回结果的最大数量，用于分页控制')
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
        title: '搜索知识库',
        description: '在指定知识库中进行智能搜索，支持多种搜索算法（语义搜索、关键词搜索、全文搜索、混合搜索），可设置相关性阈值和结果重排序',
        inputSchema: {
          knowledge_base_id: z.string().describe('目标知识库的唯一标识符'),
          query: z.string().describe('搜索查询内容，支持自然语言表达'),
          top_k: z.number().optional().describe('返回搜索结果的数量，默认为3个最相关结果'),
          search_method: z.enum(['keyword_search', 'semantic_search', 'full_text_search', 'hybrid_search']).optional().describe('搜索算法类型：keyword_search(关键词匹配)、semantic_search(语义搜索，默认)、full_text_search(全文搜索)、hybrid_search(混合搜索)'),
          score_threshold: z.number().optional().describe('搜索结果相关性分数的最小阈值，低于此分数的结果将被过滤'),
          score_threshold_enabled: z.boolean().optional().describe('是否启用分数阈值过滤功能'),
          reranking_enable: z.boolean().optional().describe('是否启用搜索结果重排序功能，默认为true，可提高结果准确性')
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
        title: '查看知识库详情',
        description: '获取指定知识库的详细信息，包括知识库名称、描述、文档总数、创建时间等元数据信息',
        inputSchema: {
          knowledge_base_id: z.string().describe('要查询的知识库唯一标识符')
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
        title: '查看文档详情',
        description: '获取知识库中指定文档的详细信息，包括文档名称、字符数、访问次数、位置序号、创建和更新时间等',
        inputSchema: {
          knowledge_base_id: z.string().describe('文档所属知识库的唯一标识符'),
          document_id: z.string().describe('要查询的文档唯一标识符')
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
        title: '列出文档列表',
        description: '获取指定知识库中的所有文档列表，支持分页查询，返回文档基本信息包括名称、字符数、访问次数、位置等',
        inputSchema: {
          knowledge_base_id: z.string().describe('要查询文档的知识库唯一标识符'),
          limit: z.number().optional().describe('返回结果的最大数量，用于分页控制')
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
        title: '查询文档分段',
        description: '获取指定文档的所有分段信息，分段是文档的基本检索单元，支持关键词过滤、状态筛选和分页查询',
        inputSchema: {
          dataset_id: z.string().describe('数据集（知识库）的唯一标识符'),
          document_id: z.string().describe('要查询分段的文档唯一标识符'),
          keyword: z.string().optional().describe('搜索关键词，用于在分段内容中进行模糊匹配'),
          status: z.string().optional().describe('分段状态过滤，例如 "completed"(已完成)、"processing"(处理中)等'),
          page: z.number().optional().describe('页码，从1开始，用于分页查询'),
          limit: z.number().optional().describe('每页返回的分段数量，默认20，最大100')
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
        title: '查询子分段',
        description: '获取指定分段的所有子分段信息，子分段是对父分段的进一步细分，提供更精细的内容粒度，支持关键词搜索和分页',
        inputSchema: {
          dataset_id: z.string().describe('数据集（知识库）的唯一标识符'),
          document_id: z.string().describe('文档的唯一标识符'),
          segment_id: z.string().describe('父分段的唯一标识符'),
          keyword: z.string().optional().describe('搜索关键词，用于在子分段内容中进行模糊匹配'),
          page: z.number().optional().describe('页码，从1开始，默认为1'),
          limit: z.number().optional().describe('每页返回的子分段数量，默认20，最大100')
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
        title: '查询分段详情',
        description: '获取指定分段的完整详细信息，包括分段内容、签名内容、答案、关键词、子分段列表、处理状态等全部元数据',
        inputSchema: {
          dataset_id: z.string().describe('数据集（知识库）的唯一标识符'),
          document_id: z.string().describe('文档的唯一标识符'),
          segment_id: z.string().describe('要查询详情的分段唯一标识符')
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