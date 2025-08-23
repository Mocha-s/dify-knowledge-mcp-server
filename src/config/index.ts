/**
 * Configuration Management
 * 配置管理模块 - 环境变量和默认配置
 */

import { config as dotenvConfig } from 'dotenv';

dotenvConfig();

export interface DifyConfig {
  apiKey: string;
  baseUrl: string;
  timeout: number;
  maxRetries: number;
}

export interface ServerConfig {
  host: string;
  port: number;
  logLevel: string;
  allowedOrigins: string[];
}

export const config = {
  dify: {
    apiKey: process.env.DIFY_API_KEY || '',
    baseUrl: process.env.DIFY_API_BASE_URL || 'https://api.dify.ai/v1',
    timeout: parseInt(process.env.DIFY_TIMEOUT || '30000'),
    maxRetries: parseInt(process.env.DIFY_MAX_RETRIES || '3')
  } as DifyConfig,
  
  server: {
    host: process.env.MCP_HOST || '127.0.0.1',
    port: parseInt(process.env.MCP_PORT || '3000'),
    logLevel: process.env.MCP_LOG_LEVEL || 'INFO',
    allowedOrigins: process.env.MCP_ALLOWED_ORIGINS?.split(',') || ['*']
  } as ServerConfig
};

// 验证必需配置
if (!config.dify.apiKey) {
  console.warn('⚠️  DIFY_API_KEY not set - server will start but API calls will fail');
}