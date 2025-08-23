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
    document_id?: string;
    document_name?: string;
    content?: string;
    score?: number;
    segment_id?: string;
    title?: string;
    text?: string;
  }>;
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
    options: { top_k?: number } = {}
  ): Promise<SearchResult> {
    const body = {
      query,
      retrieval_model: {
        search_method: 'semantic_search',
        reranking_enable: true,
        reranking_model: {
          reranking_provider_name: '',
          reranking_model_name: ''
        },
        top_k: options.top_k || 3,
        score_threshold_enabled: false
      }
    };

    const response = await this.request<any>(`/datasets/${knowledgeBaseId}/retrieve`, {
      method: 'POST',
      body: JSON.stringify(body)
    });

    // Handle different response formats
    return {
      query,
      results: response.data || response.records || []
    };
  }
}