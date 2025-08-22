"""
MCP服务安全配置增强模块
实现Origin验证、会话管理、速率限制等安全机制
"""
import os
import json
import secrets
import hashlib
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass
from datetime import datetime, timedelta
import jwt
from urllib.parse import urlparse
import time
import logging

@dataclass
class SecurityConfig:
    """安全配置数据类"""
    # CORS配置
    allowed_origins: List[str]
    allow_credentials: bool = True
    max_age: int = 3600
    
    # 会话配置
    session_timeout_minutes: int = 30
    session_secret: str = ""
    use_jwt_sessions: bool = True
    
    # 速率限制
    rate_limit_requests_per_minute: int = 60
    rate_limit_burst_size: int = 10
    
    # Origin验证
    strict_origin_check: bool = True
    allow_localhost: bool = True
    
    # 安全头配置
    security_headers: Dict[str, str] = None
    
    def __post_init__(self):
        if not self.session_secret:
            self.session_secret = secrets.token_urlsafe(32)
        
        if self.security_headers is None:
            self.security_headers = {
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY", 
                "X-XSS-Protection": "1; mode=block",
                "Strict-Transport-Security": "max-age=31536000; includeSubDomains"
            }

class OriginValidator:
    """Origin验证器 - 防止DNS重绑攻击"""
    
    def __init__(self, allowed_origins: List[str], allow_localhost: bool = True):
        self.allowed_origins = set(allowed_origins)
        self.allow_localhost = allow_localhost
        self.logger = logging.getLogger(__name__)
    
    def validate_origin(self, origin: Optional[str], host: Optional[str] = None) -> bool:
        """
        验证请求Origin是否安全
        
        Args:
            origin: HTTP Origin头
            host: HTTP Host头 (可选)
            
        Returns:
            bool: 是否通过验证
        """
        if not origin:
            # 某些客户端可能不发送Origin头
            self.logger.warning("请求缺少Origin头")
            return False
        
        # 解析Origin
        parsed_origin = urlparse(origin)
        
        # 检查是否在白名单中
        if origin in self.allowed_origins:
            return True
        
        # localhost特殊处理
        if self.allow_localhost and self._is_localhost(parsed_origin.hostname):
            return True
        
        # 检查是否为潜在的DNS重绑攻击
        if self._is_potential_dns_rebinding(parsed_origin, host):
            self.logger.error(f"检测到潜在DNS重绑攻击: origin={origin}, host={host}")
            return False
        
        self.logger.warning(f"Origin未在白名单中: {origin}")
        return False
    
    def _is_localhost(self, hostname: Optional[str]) -> bool:
        """检查是否为localhost"""
        if not hostname:
            return False
        
        localhost_variants = {
            "localhost", "127.0.0.1", "::1", 
            "0.0.0.0"  # 仅开发环境
        }
        return hostname.lower() in localhost_variants
    
    def _is_potential_dns_rebinding(self, parsed_origin, host: Optional[str]) -> bool:
        """检查是否为DNS重绑攻击"""
        if not host:
            return False
        
        # 简单的重绑检测：Origin和Host不匹配
        origin_host = parsed_origin.netloc
        return origin_host != host and not self._is_localhost(parsed_origin.hostname)

class SessionManager:
    """会话管理器 - 支持JWT和传统session两种模式"""
    
    def __init__(self, config: SecurityConfig):
        self.config = config
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.logger = logging.getLogger(__name__)
        
        # 清理过期会话的定时任务可以在生产环境中用后台任务实现
        
    def create_session(self, client_info: Dict[str, Any]) -> str:
        """创建新会话"""
        if self.config.use_jwt_sessions:
            return self._create_jwt_session(client_info)
        else:
            return self._create_traditional_session(client_info)
    
    def validate_session(self, session_id: str) -> bool:
        """验证会话有效性"""
        if self.config.use_jwt_sessions:
            return self._validate_jwt_session(session_id)
        else:
            return self._validate_traditional_session(session_id)
    
    def cleanup_expired_sessions(self) -> int:
        """清理过期会话，返回清理数量"""
        if self.config.use_jwt_sessions:
            return 0  # JWT自验证，无需清理
        
        now = datetime.utcnow()
        expired_sessions = []
        
        for session_id, session_data in self.sessions.items():
            expires_at = datetime.fromisoformat(session_data['expires_at'])
            if expires_at < now:
                expired_sessions.append(session_id)
        
        for session_id in expired_sessions:
            del self.sessions[session_id]
        
        self.logger.info(f"清理了 {len(expired_sessions)} 个过期会话")
        return len(expired_sessions)
    
    def _create_jwt_session(self, client_info: Dict[str, Any]) -> str:
        """创建JWT会话"""
        payload = {
            'client_info': client_info,
            'iat': datetime.utcnow(),
            'exp': datetime.utcnow() + timedelta(minutes=self.config.session_timeout_minutes),
            'jti': secrets.token_urlsafe(16)  # JWT ID
        }
        
        return jwt.encode(
            payload, 
            self.config.session_secret, 
            algorithm='HS256'
        )
    
    def _validate_jwt_session(self, session_token: str) -> bool:
        """验证JWT会话"""
        try:
            payload = jwt.decode(
                session_token,
                self.config.session_secret,
                algorithms=['HS256']
            )
            return True
        except jwt.ExpiredSignatureError:
            self.logger.warning("JWT会话已过期")
            return False
        except jwt.InvalidTokenError as e:
            self.logger.warning(f"无效JWT会话: {str(e)}")
            return False
    
    def _create_traditional_session(self, client_info: Dict[str, Any]) -> str:
        """创建传统会话"""
        session_id = secrets.token_urlsafe(32)
        
        self.sessions[session_id] = {
            'client_info': client_info,
            'created_at': datetime.utcnow().isoformat(),
            'expires_at': (datetime.utcnow() + timedelta(minutes=self.config.session_timeout_minutes)).isoformat(),
            'last_activity': datetime.utcnow().isoformat()
        }
        
        return session_id
    
    def _validate_traditional_session(self, session_id: str) -> bool:
        """验证传统会话"""
        if session_id not in self.sessions:
            return False
        
        session_data = self.sessions[session_id]
        expires_at = datetime.fromisoformat(session_data['expires_at'])
        
        if expires_at < datetime.utcnow():
            del self.sessions[session_id]
            return False
        
        # 更新最后活动时间
        session_data['last_activity'] = datetime.utcnow().isoformat()
        return True

class RateLimiter:
    """速率限制器 - 基于令牌桶算法"""
    
    def __init__(self, config: SecurityConfig):
        self.requests_per_minute = config.rate_limit_requests_per_minute
        self.burst_size = config.rate_limit_burst_size
        self.clients: Dict[str, Dict[str, Any]] = {}
        self.logger = logging.getLogger(__name__)
    
    def check_rate_limit(self, client_id: str) -> tuple[bool, Dict[str, Any]]:
        """
        检查客户端是否超过速率限制
        
        Returns:
            (是否允许, 限制信息)
        """
        now = time.time()
        
        if client_id not in self.clients:
            self.clients[client_id] = {
                'tokens': self.burst_size,
                'last_refill': now,
                'total_requests': 0
            }
        
        client_data = self.clients[client_id]
        
        # 令牌桶补充
        time_passed = now - client_data['last_refill']
        tokens_to_add = (time_passed / 60.0) * self.requests_per_minute
        client_data['tokens'] = min(
            self.burst_size, 
            client_data['tokens'] + tokens_to_add
        )
        client_data['last_refill'] = now
        
        # 检查是否有可用令牌
        if client_data['tokens'] >= 1:
            client_data['tokens'] -= 1
            client_data['total_requests'] += 1
            
            limit_info = {
                'remaining': int(client_data['tokens']),
                'reset_after': 60,
                'total_requests': client_data['total_requests']
            }
            return True, limit_info
        else:
            limit_info = {
                'remaining': 0,
                'reset_after': int(60 - (time_passed % 60)),
                'retry_after': int(60 - (time_passed % 60))
            }
            self.logger.warning(f"客户端 {client_id} 触发速率限制")
            return False, limit_info

class SecurityMiddleware:
    """安全中间件 - 集成所有安全功能"""
    
    def __init__(self, config_path: Optional[str] = None):
        self.config = self._load_security_config(config_path)
        self.origin_validator = OriginValidator(
            self.config.allowed_origins,
            self.config.allow_localhost
        )
        self.session_manager = SessionManager(self.config)
        self.rate_limiter = RateLimiter(self.config)
        self.logger = logging.getLogger(__name__)
    
    def validate_request(self, headers: Dict[str, str], 
                        client_ip: str) -> tuple[bool, Dict[str, Any]]:
        """
        验证请求安全性
        
        Returns:
            (是否通过验证, 验证结果)
        """
        # 1. Origin验证
        origin = headers.get('origin') or headers.get('Origin')
        host = headers.get('host') or headers.get('Host')
        
        if not self.origin_validator.validate_origin(origin, host):
            return False, {
                'error': 'origin_validation_failed',
                'message': '请求来源验证失败'
            }
        
        # 2. 速率限制检查
        allowed, limit_info = self.rate_limiter.check_rate_limit(client_ip)
        if not allowed:
            return False, {
                'error': 'rate_limit_exceeded',
                'message': '请求频率超限',
                'limit_info': limit_info
            }
        
        # 3. 会话验证（如果有会话头）
        session_id = headers.get('mcp-session-id')
        if session_id and not self.session_manager.validate_session(session_id):
            return False, {
                'error': 'invalid_session',
                'message': '会话无效或已过期'
            }
        
        return True, {
            'limit_info': limit_info,
            'session_valid': session_id is not None
        }
    
    def get_security_headers(self) -> Dict[str, str]:
        """获取安全响应头"""
        return self.config.security_headers.copy()
    
    def _load_security_config(self, config_path: Optional[str]) -> SecurityConfig:
        """加载安全配置"""
        # 默认配置
        default_config = {
            "allowed_origins": [],
            "allow_credentials": True,
            "session_timeout_minutes": 30,
            "rate_limit_requests_per_minute": 60,
            "rate_limit_burst_size": 10,
            "strict_origin_check": True,
            "allow_localhost": True
        }
        
        # 从环境变量加载
        env_config = self._load_from_env()
        default_config.update(env_config)
        
        # 从配置文件加载
        if config_path and os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                file_config = json.load(f)
                default_config.update(file_config)
        
        return SecurityConfig(**default_config)
    
    def _load_from_env(self) -> Dict[str, Any]:
        """从环境变量加载配置"""
        config = {}
        
        # CORS配置
        if os.getenv('MCP_ALLOWED_ORIGINS'):
            config['allowed_origins'] = os.getenv('MCP_ALLOWED_ORIGINS').split(',')
        
        # 会话配置
        if os.getenv('MCP_SESSION_TIMEOUT'):
            config['session_timeout_minutes'] = int(os.getenv('MCP_SESSION_TIMEOUT'))
        
        if os.getenv('MCP_SESSION_SECRET'):
            config['session_secret'] = os.getenv('MCP_SESSION_SECRET')
        
        # 速率限制
        if os.getenv('MCP_RATE_LIMIT_RPM'):
            config['rate_limit_requests_per_minute'] = int(os.getenv('MCP_RATE_LIMIT_RPM'))
        
        if os.getenv('MCP_RATE_LIMIT_BURST'):
            config['rate_limit_burst_size'] = int(os.getenv('MCP_RATE_LIMIT_BURST'))
        
        # 安全选项
        if os.getenv('MCP_STRICT_ORIGIN') is not None:
            config['strict_origin_check'] = os.getenv('MCP_STRICT_ORIGIN').lower() == 'true'
        
        if os.getenv('MCP_ALLOW_LOCALHOST') is not None:
            config['allow_localhost'] = os.getenv('MCP_ALLOW_LOCALHOST').lower() == 'true'
        
        return config

# 使用示例
if __name__ == "__main__":
    # 创建安全中间件
    security = SecurityMiddleware()
    
    # 模拟请求验证
    test_headers = {
        'origin': 'https://app.dify.ai',
        'host': 'localhost:8000',
        'user-agent': 'DifyClient/1.0'
    }
    
    valid, result = security.validate_request(test_headers, '192.168.1.100')
    print(f"请求验证结果: {valid}")
    print(f"验证详情: {result}")
    
    # 获取安全响应头
    headers = security.get_security_headers()
    print(f"安全响应头: {headers}")