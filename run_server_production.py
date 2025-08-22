#!/usr/bin/env python3
"""
Production HTTP Server Entry Point
生产环境 MCP HTTP 服务器启动入口
"""

import asyncio
import logging
import logging.handlers
import sys
import signal
import os
import json
from pathlib import Path
from typing import Dict, Any

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.transport.streamable_http import StreamableHTTPTransport
from src.server.mcp_server import MCPServer


class ProductionServer:
    """
    生产环境服务器
    """
    
    def __init__(self):
        self.config = self.load_production_config()
        self.setup_production_logging()
        self.mcp_server = None
        self.transport = None
    
    def load_production_config(self) -> Dict[str, Any]:
        """
        加载生产环境配置
        """
        # 默认生产配置
        config = {
            # 服务器基础配置
            "server_name": "Dify Knowledge MCP Server",
            "server_version": "1.0.0",
            "host": "0.0.0.0",
            "port": 8000,
            
            # 生产环境特定配置
            "debug": False,
            "reload": False,
            "log_level": "INFO",
            
            # CORS 配置（生产环境严格）
            "cors_enabled": True,
            "allowed_origins": [],  # 生产环境需要明确指定
            
            # 会话配置
            "session_timeout": 1800,  # 30分钟
            "enable_logging": True,
            
            # 注册表路径
            "registry_path": "src/registry/tools.json",
            
            # 工具管理器配置
            "timeout_seconds": 60,
            "max_retries": 5,
            "circuit_breaker": {
                "failure_threshold": 10,
                "reset_timeout_seconds": 120
            },
            
            # 安全配置
            "strict_schema": True,
            "filter_sensitive_data": True,
            
            # 性能配置
            "max_concurrent_connections": 100,
            "request_timeout": 120
        }
        
        # 从环境变量覆盖配置
        self.apply_environment_overrides(config)
        
        # 从配置文件覆盖（如果存在）
        config_file = Path("config/server_config.json")
        if config_file.exists():
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    file_config = json.load(f)
                config.update(file_config)
            except Exception as e:
                print(f"Warning: Failed to load config file {config_file}: {e}")
        
        return config
    
    def apply_environment_overrides(self, config: Dict[str, Any]):
        """
        应用环境变量覆盖
        """
        # 服务器配置
        if host := os.getenv("MCP_HOST"):
            config["host"] = host
        
        if port := os.getenv("MCP_PORT"):
            try:
                config["port"] = int(port)
            except ValueError:
                print(f"Warning: Invalid MCP_PORT value: {port}")
        
        if log_level := os.getenv("MCP_LOG_LEVEL"):
            if log_level.upper() in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
                config["log_level"] = log_level.upper()
        
        # CORS 配置
        if origins := os.getenv("MCP_ALLOWED_ORIGINS"):
            config["allowed_origins"] = [origin.strip() for origin in origins.split(",")]
        
        # 会话配置
        if timeout := os.getenv("MCP_SESSION_TIMEOUT"):
            try:
                config["session_timeout"] = int(timeout)
            except ValueError:
                print(f"Warning: Invalid MCP_SESSION_TIMEOUT value: {timeout}")
        
        # 工具配置
        if tool_timeout := os.getenv("MCP_TOOL_TIMEOUT"):
            try:
                config["timeout_seconds"] = int(tool_timeout)
            except ValueError:
                print(f"Warning: Invalid MCP_TOOL_TIMEOUT value: {tool_timeout}")
        
        if max_retries := os.getenv("MCP_MAX_RETRIES"):
            try:
                config["max_retries"] = int(max_retries)
            except ValueError:
                print(f"Warning: Invalid MCP_MAX_RETRIES value: {max_retries}")
        
        # 安全配置
        if strict_schema := os.getenv("MCP_STRICT_SCHEMA"):
            config["strict_schema"] = strict_schema.lower() in ("true", "1", "yes", "on")
    
    def setup_production_logging(self):
        """
        设置生产环境日志
        """
        # 创建日志目录
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)
        
        # 配置根日志记录器
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, self.config["log_level"]))
        
        # 清除默认处理器
        root_logger.handlers.clear()
        
        # 文件处理器（带轮转）
        file_handler = logging.handlers.RotatingFileHandler(
            log_dir / "mcp_server.log",
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(getattr(logging, self.config["log_level"]))
        
        # 控制台处理器
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        
        # 错误处理器（单独的错误日志）
        error_handler = logging.handlers.RotatingFileHandler(
            log_dir / "mcp_server_error.log",
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=3,
            encoding='utf-8'
        )
        error_handler.setLevel(logging.ERROR)
        
        # 格式化器
        detailed_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
        )
        simple_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s'
        )
        
        file_handler.setFormatter(detailed_formatter)
        console_handler.setFormatter(simple_formatter)
        error_handler.setFormatter(detailed_formatter)
        
        # 添加处理器
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)
        root_logger.addHandler(error_handler)
        
        # 设置第三方库日志级别
        logging.getLogger("aiohttp").setLevel(logging.WARNING)
        logging.getLogger("asyncio").setLevel(logging.WARNING)
        
        # 记录配置信息
        logger = logging.getLogger(__name__)
        logger.info(f"Logging configured: level={self.config['log_level']}, dir={log_dir}")
    
    async def start_server(self):
        """
        启动生产服务器
        """
        logger = logging.getLogger(__name__)
        logger.info("=" * 60)
        logger.info("🚀 Starting Dify Knowledge MCP Server (Production)")
        logger.info("=" * 60)
        
        # 验证生产配置
        self.validate_production_config()
        
        try:
            # 创建 MCP 服务器
            self.mcp_server = MCPServer(config=self.config)
            
            # 创建 HTTP 传输层
            self.transport = StreamableHTTPTransport(
                config={
                    "host": self.config["host"],
                    "port": self.config["port"],
                    **self.config
                },
                message_handler=self.mcp_server.handle_jsonrpc_request
            )
            
            # 启动传输层
            await self.transport.start()
            
            logger.info(f"✅ Server started successfully!")
            logger.info(f"🌐 Listening on: {self.config['host']}:{self.config['port']}")
            logger.info(f"📡 MCP Endpoint: /mcp")
            logger.info(f"🏥 Health Check: /health")
            logger.info(f"📊 Status Page: /status")
            logger.info(f"🔒 CORS Origins: {self.config['allowed_origins']}")
            logger.info(f"🔧 Debug Mode: {self.config['debug']}")
            logger.info(f"📝 Log Level: {self.config['log_level']}")
            logger.info("=" * 60)
            
        except Exception as e:
            logger.error(f"❌ Failed to start server: {str(e)}")
            raise
    
    def validate_production_config(self):
        """
        验证生产配置
        """
        logger = logging.getLogger(__name__)
        warnings = []
        
        # 检查 CORS 配置
        if "*" in self.config.get("allowed_origins", []):
            warnings.append("CORS allows all origins (*) - consider restricting in production")
        
        # 检查调试模式
        if self.config.get("debug", False):
            warnings.append("Debug mode is enabled - should be disabled in production")
        
        # 检查绑定地址
        if self.config.get("host") == "0.0.0.0":
            logger.info("Server will listen on all interfaces (0.0.0.0)")
        
        # 输出警告
        for warning in warnings:
            logger.warning(f"⚠️  {warning}")
        
        if warnings:
            logger.warning("Please review production configuration warnings above")
    
    async def stop_server(self):
        """
        停止服务器
        """
        logger = logging.getLogger(__name__)
        logger.info("🛑 Gracefully stopping server...")
        
        try:
            if self.transport:
                await self.transport.stop()
            
            if self.mcp_server:
                await self.mcp_server.shutdown()
            
            logger.info("✅ Server stopped successfully")
            
        except Exception as e:
            logger.error(f"❌ Error stopping server: {str(e)}")
    
    def setup_signal_handlers(self):
        """
        设置信号处理器
        """
        def signal_handler(signum, frame):
            logger = logging.getLogger(__name__)
            logger.info(f"📡 Received signal {signum}, initiating graceful shutdown...")
            
            # 创建停止任务
            if hasattr(self, '_stop_event') and not self._stop_event.is_set():
                self._stop_event.set()
            else:
                # 如果已经收到信号但服务器仍在运行，强制退出
                logger.warning("⚠️  Force exiting due to repeated signals...")
                os._exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Unix 系统支持 SIGHUP 重载配置
        if hasattr(signal, 'SIGHUP'):
            def reload_handler(signum, frame):
                logger = logging.getLogger(__name__)
                logger.info("📡 Received SIGHUP, reloading configuration...")
                # TODO: 实现配置重载
            
            signal.signal(signal.SIGHUP, reload_handler)
    
    async def run(self):
        """
        运行生产服务器主循环
        """
        self.setup_signal_handlers()
        self._stop_event = asyncio.Event()
        
        try:
            await self.start_server()
            
            # 等待停止信号
            await self._stop_event.wait()
            
        except KeyboardInterrupt:
            # 直接处理 KeyboardInterrupt，无需额外日志
            pass
        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.error(f"❌ Unexpected error: {str(e)}", exc_info=True)
        finally:
            await self.stop_server()


def main():
    """
    主函数
    """
    import argparse
    
    parser = argparse.ArgumentParser(description="Dify Knowledge MCP Server - Production")
    parser.add_argument("--host", help="Host to bind to")
    parser.add_argument("--port", type=int, help="Port to bind to")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], help="Log level")
    parser.add_argument("--config", help="Configuration file path")
    
    args = parser.parse_args()
    
    # 设置命令行参数作为环境变量
    if args.host:
        os.environ["MCP_HOST"] = args.host
    if args.port:
        os.environ["MCP_PORT"] = str(args.port)
    if args.log_level:
        os.environ["MCP_LOG_LEVEL"] = args.log_level
    
    server = ProductionServer()
    
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        print("\n👋 Server shutdown complete")
    except Exception as e:
        print(f"❌ Fatal error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()