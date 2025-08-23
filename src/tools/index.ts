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
    search_method?: 'keyword_search' | 'semantic_search' | 'full_text_search' | 'hybrid_search';
    score_threshold?: number;
    score_threshold_enabled?: boolean;
    reranking_enable?: boolean;
  }) {
    try {
      const result = await this.client.searchKnowledgeBase(
        options.knowledge_base_id,
        options.query,
        { 
          top_k: options.top_k,
          search_method: options.search_method,
          score_threshold: options.score_threshold,
          score_threshold_enabled: options.score_threshold_enabled,
          reranking_enable: options.reranking_enable
        }
      );
      
      const results = result.results || [];
      
      return {
        success: true,
        message: `Search completed using ${options.search_method || 'semantic_search'} method, found ${results.length} relevant documents`,
        data: {
          query: result.query,
          search_method: options.search_method || 'semantic_search',
          results: results.map(r => ({
            segment_id: r.segment_id || 'unknown',
            document_id: r.document_id || 'unknown',
            document_name: r.document_name || 'Unknown Document',
            content: r.content || '',
            relevance_score: r.score || 0,
            word_count: r.word_count || 0,
            keywords: r.keywords || [],
            position: r.position || 0,
            status: r.status || 'unknown'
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

  async getDocumentSegments(options: {
    dataset_id: string;
    document_id: string;
    keyword?: string;
    status?: string;
    page?: number;
    limit?: number;
  }) {
    try {
      const result = await this.client.getDocumentSegments(
        options.dataset_id,
        options.document_id,
        {
          keyword: options.keyword,
          status: options.status,
          page: options.page,
          limit: options.limit
        }
      );
      
      return {
        success: true,
        message: `Successfully retrieved ${result.data.length} document segments`,
        data: {
          segments: result.data.map(segment => ({
            id: segment.id,
            position: segment.position,
            document_id: segment.document_id,
            content: segment.content,
            answer: segment.answer,
            word_count: segment.word_count,
            tokens: segment.tokens,
            keywords: segment.keywords,
            hit_count: segment.hit_count,
            enabled: segment.enabled,
            status: segment.status,
            created_at: segment.created_at,
            indexing_at: segment.indexing_at,
            completed_at: segment.completed_at
          })),
          doc_form: result.doc_form,
          has_more: result.has_more,
          limit: result.limit,
          total: result.total,
          page: result.page
        }
      };
    } catch (error) {
      return {
        success: false,
        message: `Failed to get document segments: ${error instanceof Error ? error.message : 'Unknown error'}`,
        data: null
      };
    }
  }

  async getChildSegments(options: {
    dataset_id: string;
    document_id: string;
    segment_id: string;
    keyword?: string;
    page?: number;
    limit?: number;
  }) {
    try {
      const result = await this.client.getChildSegments(
        options.dataset_id,
        options.document_id,
        options.segment_id,
        {
          keyword: options.keyword,
          page: options.page,
          limit: options.limit
        }
      );
      
      return {
        success: true,
        message: `Successfully retrieved ${result.data.length} child segments`,
        data: {
          child_segments: result.data.map(child => ({
            id: child.id,
            segment_id: child.segment_id,
            content: child.content,
            word_count: child.word_count,
            tokens: child.tokens,
            status: child.status,
            created_at: child.created_at,
            indexing_at: child.indexing_at,
            completed_at: child.completed_at
          })),
          total: result.total,
          total_pages: result.total_pages,
          page: result.page,
          limit: result.limit
        }
      };
    } catch (error) {
      return {
        success: false,
        message: `Failed to get child segments: ${error instanceof Error ? error.message : 'Unknown error'}`,
        data: null
      };
    }
  }

  async getSegmentDetail(options: {
    dataset_id: string;
    document_id: string;
    segment_id: string;
  }) {
    try {
      const result = await this.client.getSegmentDetail(
        options.dataset_id,
        options.document_id,
        options.segment_id
      );
      
      const segment = result.data;
      
      return {
        success: true,
        message: `Segment details retrieved successfully`,
        data: {
          id: segment.id,
          position: segment.position,
          document_id: segment.document_id,
          content: segment.content,
          sign_content: segment.sign_content,
          answer: segment.answer,
          word_count: segment.word_count,
          tokens: segment.tokens,
          keywords: segment.keywords,
          hit_count: segment.hit_count,
          enabled: segment.enabled,
          status: segment.status,
          created_at: segment.created_at,
          updated_at: segment.updated_at,
          indexing_at: segment.indexing_at,
          completed_at: segment.completed_at,
          child_chunks: segment.child_chunks,
          doc_form: result.doc_form
        }
      };
    } catch (error) {
      return {
        success: false,
        message: `Failed to get segment details: ${error instanceof Error ? error.message : 'Unknown error'}`,
        data: null
      };
    }
  }
}