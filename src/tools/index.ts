/**
 * Dify Knowledge Tools
 * 整合所有Dify知识库工具的业务逻辑
 */

import { DifyApiClient } from '../client/dify-api.js';

export class DifyKnowledgeTools {
  private client: DifyApiClient;

  constructor() {
    this.client = new DifyApiClient();
  }

  async listKnowledgeBases(options: { limit?: number } = {}) {
    try {
      const result = await this.client.listKnowledgeBases(options);
      
      return {
        success: true,
        message: `Successfully retrieved ${result.data.length} knowledge bases`,
        data: {
          total: result.total,
          knowledge_bases: result.data.map(kb => ({
            id: kb.id,
            name: kb.name,
            description: kb.description,
            document_count: kb.document_count,
            created_at: kb.created_at
          }))
        }
      };
    } catch (error) {
      return {
        success: false,
        message: `Failed to list knowledge bases: ${error instanceof Error ? error.message : 'Unknown error'}`,
        data: null
      };
    }
  }

  async searchKnowledgeBase(options: {
    knowledge_base_id: string;
    query: string;
    top_k?: number;
  }) {
    try {
      const result = await this.client.searchKnowledgeBase(
        options.knowledge_base_id,
        options.query,
        { top_k: options.top_k }
      );
      
      const results = result.results || [];
      
      return {
        success: true,
        message: `Search completed, found ${results.length} relevant documents`,
        data: {
          query: result.query,
          results: results.map(r => ({
            document_id: r.document_id || r.segment_id || 'unknown',
            document_name: r.document_name || r.title || 'Unknown Document',
            content: r.content || r.text || '',
            relevance_score: r.score || 0
          }))
        }
      };
    } catch (error) {
      return {
        success: false,
        message: `Search failed: ${error instanceof Error ? error.message : 'Unknown error'}`,
        data: null
      };
    }
  }

  async showKnowledgeBase(options: { knowledge_base_id: string }) {
    try {
      const knowledgeBase = await this.client.getKnowledgeBase(options.knowledge_base_id);
      
      return {
        success: true,
        message: `Knowledge base details retrieved successfully`,
        data: {
          id: knowledgeBase.id,
          name: knowledgeBase.name,
          description: knowledgeBase.description,
          document_count: knowledgeBase.document_count,
          created_at: knowledgeBase.created_at
        }
      };
    } catch (error) {
      return {
        success: false,
        message: `Failed to get knowledge base details: ${error instanceof Error ? error.message : 'Unknown error'}`,
        data: null
      };
    }
  }

  async showDocumentDetails(options: {
    knowledge_base_id: string;
    document_id: string;
  }) {
    try {
      const document = await this.client.getDocument(
        options.knowledge_base_id,
        options.document_id
      );
      
      return {
        success: true,
        message: `Document details retrieved successfully`,
        data: {
          id: document.id,
          name: document.name,
          character_count: document.character_count,
          hit_count: document.hit_count,
          position: document.position,
          created_at: document.created_at,
          updated_at: document.updated_at
        }
      };
    } catch (error) {
      return {
        success: false,
        message: `Failed to get document details: ${error instanceof Error ? error.message : 'Unknown error'}`,
        data: null
      };
    }
  }

  async listDocuments(options: {
    knowledge_base_id: string;
    limit?: number;
  }) {
    try {
      const result = await this.client.listDocuments(
        options.knowledge_base_id,
        { limit: options.limit }
      );
      
      return {
        success: true,
        message: `Successfully retrieved ${result.data.length} documents`,
        data: {
          total: result.total,
          documents: result.data.map(doc => ({
            id: doc.id,
            name: doc.name,
            character_count: doc.character_count,
            hit_count: doc.hit_count,
            position: doc.position,
            created_at: doc.created_at,
            updated_at: doc.updated_at
          }))
        }
      };
    } catch (error) {
      return {
        success: false,
        message: `Failed to list documents: ${error instanceof Error ? error.message : 'Unknown error'}`,
        data: null
      };
    }
  }
}