/**
 * Dify API Client
 * Dify知识库API客户端封装
 */

import { config } from '../config/index.js';

export interface KnowledgeBase {
  id: string;
  name: string;
  description: string;
  document_count: number;
  created_at: string;
}

export interface Document {
  id: string;
  name: string;
  character_count: number;
  hit_count: number;
  position: number;
  created_at: string;
  updated_at: string;
}

export interface SearchResult {
  query: string;
  results: Array<{
    segment_id?: string;
    document_id?: string;
    document_name?: string;
    content?: string;
    score?: number;
    word_count?: number;
    keywords?: string[];
    position?: number;
    status?: string;
  }>;
}

export interface DocumentSegment {
  id: string;
  position: number;
  document_id: string;
  content: string;
  answer: string;
  word_count: number;
  tokens: number;
  keywords: string[];
  index_node_id: string;
  index_node_hash: string;
  hit_count: number;
  enabled: boolean;
  disabled_at: string | null;
  disabled_by: string | null;
  status: string;
  created_by: string;
  created_at: number;
  indexing_at: number;
  completed_at: number;
  error: string | null;
  stopped_at: string | null;
}

export interface ChildSegment {
  id: string;
  segment_id: string;
  content: string;
  word_count: number;
  tokens: number;
  index_node_id: string;
  index_node_hash: string;
  status: string;
  created_by: string;
  created_at: number;
  indexing_at: number;
  completed_at: number;
  error: string | null;
  stopped_at: string | null;
}

export interface SegmentDetail {
  id: string;
  position: number;
  document_id: string;
  content: string;
  sign_content: string;
  answer: string;
  word_count: number;
  tokens: number;
  keywords: string[];
  index_node_id: string;
  index_node_hash: string;
  hit_count: number;
  enabled: boolean;
  status: string;
  created_by: string;
  created_at: number;
  updated_at: number;
  indexing_at: number;
  completed_at: number;
  error: string | null;
  child_chunks: ChildSegment[];
}

export class DifyApiClient {
  private baseUrl: string;
  private apiKey: string;
  private timeout: number;

  constructor() {
    this.baseUrl = config.dify.baseUrl;
    this.apiKey = config.dify.apiKey;
    this.timeout = config.dify.timeout;
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`;
    
    const response = await fetch(url, {
      ...options,
      headers: {
        'Authorization': `Bearer ${this.apiKey}`,
        'Content-Type': 'application/json',
        ...options.headers
      },
      signal: AbortSignal.timeout(this.timeout)
    });

    if (!response.ok) {
      throw new Error(`Dify API error: ${response.status} ${response.statusText}`);
    }

    return response.json() as Promise<T>;
  }

  async listKnowledgeBases(options: { limit?: number } = {}): Promise<{
    data: KnowledgeBase[];
    total: number;
  }> {
    const params = new URLSearchParams();
    if (options.limit) {
      params.set('limit', options.limit.toString());
    }

    const queryString = params.toString();
    const endpoint = `/datasets${queryString ? `?${queryString}` : ''}`;
    
    return this.request<{ data: KnowledgeBase[]; total: number }>(endpoint);
  }

  async getKnowledgeBase(knowledgeBaseId: string): Promise<KnowledgeBase> {
    return this.request<KnowledgeBase>(`/datasets/${knowledgeBaseId}`);
  }

  async listDocuments(knowledgeBaseId: string, options: { limit?: number } = {}): Promise<{
    data: Document[];
    total: number;
  }> {
    const params = new URLSearchParams();
    if (options.limit) {
      params.set('limit', options.limit.toString());
    }

    const queryString = params.toString();
    const endpoint = `/datasets/${knowledgeBaseId}/documents${queryString ? `?${queryString}` : ''}`;
    
    return this.request<{ data: Document[]; total: number }>(endpoint);
  }

  async getDocument(knowledgeBaseId: string, documentId: string): Promise<Document> {
    return this.request<Document>(`/datasets/${knowledgeBaseId}/documents/${documentId}`);
  }

  async searchKnowledgeBase(
    knowledgeBaseId: string, 
    query: string, 
    options: { 
      top_k?: number;
      search_method?: 'keyword_search' | 'semantic_search' | 'full_text_search' | 'hybrid_search';
      score_threshold?: number;
      score_threshold_enabled?: boolean;
      reranking_enable?: boolean;
    } = {}
  ): Promise<SearchResult> {
    const body = {
      query,
      retrieval_model: {
        search_method: options.search_method || 'semantic_search',
        reranking_enable: options.reranking_enable !== false, // Default to true
        reranking_model: {
          reranking_provider_name: '',
          reranking_model_name: ''
        },
        top_k: options.top_k || 3,
        score_threshold_enabled: options.score_threshold_enabled || false,
        score_threshold: options.score_threshold || null
      }
    };

    const response = await this.request<any>(`/datasets/${knowledgeBaseId}/retrieve`, {
      method: 'POST',
      body: JSON.stringify(body)
    });

    // Parse the actual Dify API response format
    const records = response.records || [];
    const results = records.map((record: any) => {
      const segment = record.segment || {};
      const document = segment.document || {};
      
      return {
        segment_id: segment.id,
        document_id: segment.document_id,
        document_name: document.name || 'Unknown Document',
        content: segment.content || '',
        score: record.score || 0,
        word_count: segment.word_count || 0,
        keywords: segment.keywords || [],
        position: segment.position || 0,
        status: segment.status || 'unknown'
      };
    });

    return {
      query: response.query?.content || query,
      results
    };
  }

  async getDocumentSegments(
    datasetId: string, 
    documentId: string, 
    options: {
      keyword?: string;
      status?: string;
      page?: number;
      limit?: number;
    } = {}
  ): Promise<{
    data: DocumentSegment[];
    doc_form: string;
    has_more: boolean;
    limit: number;
    total: number;
    page: number;
  }> {
    const params = new URLSearchParams();
    if (options.keyword) params.set('keyword', options.keyword);
    if (options.status) params.set('status', options.status);
    if (options.page) params.set('page', options.page.toString());
    if (options.limit) params.set('limit', options.limit.toString());

    const queryString = params.toString();
    const endpoint = `/datasets/${datasetId}/documents/${documentId}/segments${queryString ? `?${queryString}` : ''}`;
    
    return this.request<{
      data: DocumentSegment[];
      doc_form: string;
      has_more: boolean;
      limit: number;
      total: number;
      page: number;
    }>(endpoint);
  }

  async getChildSegments(
    datasetId: string,
    documentId: string,
    segmentId: string,
    options: {
      keyword?: string;
      page?: number;
      limit?: number;
    } = {}
  ): Promise<{
    data: ChildSegment[];
    total: number;
    total_pages: number;
    page: number;
    limit: number;
  }> {
    const params = new URLSearchParams();
    if (options.keyword) params.set('keyword', options.keyword);
    if (options.page) params.set('page', options.page.toString());
    if (options.limit) params.set('limit', options.limit.toString());

    const queryString = params.toString();
    const endpoint = `/datasets/${datasetId}/documents/${documentId}/segments/${segmentId}/child_chunks${queryString ? `?${queryString}` : ''}`;
    
    return this.request<{
      data: ChildSegment[];
      total: number;
      total_pages: number;
      page: number;
      limit: number;
    }>(endpoint);
  }

  async getSegmentDetail(
    datasetId: string,
    documentId: string,
    segmentId: string
  ): Promise<{
    data: SegmentDetail;
    doc_form: string;
  }> {
    return this.request<{
      data: SegmentDetail;
      doc_form: string;
    }>(`/datasets/${datasetId}/documents/${documentId}/segments/${segmentId}`);
  }
}