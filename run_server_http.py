#!/usr/bin/env python3
"""
Development HTTP Server Entry Point
开发环境 MCP HTTP 服务器启动入口
"""

import asyncio
import logging
import sys
import signal
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.transport.streamable_http import StreamableHTTPTransport
from src.server.mcp_server import MCPServer


class DevelopmentServer:
    """
    开发环境服务器
    """
    
    def __init__(self):
        # 开发环境配置
        self.config = {
            # 服务器基础配置
            "server_name": "Dify Knowledge MCP Server",
            "server_version": "1.0.0",
            "host": "127.0.0.1",
            "port": 8000,
            
            # 开发环境特定配置
            "debug": True,
            "reload": True,
            "log_level": "DEBUG",
            
            # CORS 配置（开发环境宽松）
            "cors_enabled": True,
            "allowed_origins": ["*"],  # 开发环境允许所有来源
            
            # 会话配置
            "session_timeout": 300,  # 5分钟
            "enable_logging": True,
            
            # 注册表路径
            "registry_path": "src/registry/tools.json",
            
            # 工具管理器配置
            "timeout_seconds": 30,
            "max_retries": 3,
            "circuit_breaker": {
                "failure_threshold": 5,
                "reset_timeout_seconds": 60
            }
        }
        
        self.setup_logging()
        self.mcp_server = None
        self.transport = None
    
    def setup_logging(self):
        """
        设置开发环境日志
        """
        logging.basicConfig(
            level=getattr(logging, self.config["log_level"]),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        # 设置第三方库日志级别
        logging.getLogger("aiohttp").setLevel(logging.INFO)
        logging.getLogger("asyncio").setLevel(logging.WARNING)
    
    async def start_server(self):
        """
        启动服务器
        """
        logger = logging.getLogger(__name__)
        logger.info("=" * 60)
        logger.info("🚀 Starting Dify Knowledge MCP Server (Development)")
        logger.info("=" * 60)
        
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
            logger.info(f"🌐 HTTP Server: http://{self.config['host']}:{self.config['port']}")
            logger.info(f"📡 MCP Endpoint: http://{self.config['host']}:{self.config['port']}/mcp")
            logger.info(f"🏥 Health Check: http://{self.config['host']}:{self.config['port']}/health")
            logger.info(f"📊 Status Page: http://{self.config['host']}:{self.config['port']}/status")
            logger.info(f"🔧 Debug Mode: {self.config['debug']}")
            logger.info(f"📝 Log Level: {self.config['log_level']}")
            logger.info("=" * 60)
            logger.info("Press Ctrl+C to stop the server")
            logger.info("=" * 60)
            
        except Exception as e:
            logger.error(f"❌ Failed to start server: {str(e)}")
            raise
    
    async def stop_server(self):
        """
        停止服务器
        """
        logger = logging.getLogger(__name__)
        logger.info("🛑 Stopping server...")
        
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
            logger.info(f"📡 Received signal {signum}")
            
            # 创建停止任务
            if hasattr(self, '_stop_event') and not self._stop_event.is_set():
                self._stop_event.set()
            else:
                # 如果已经收到信号但服务器仍在运行，强制退出
                logger.warning("⚠️  Force exiting due to repeated signals...")
                import os
                os._exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    async def run(self):
        """
        运行服务器主循环
        """
        self.setup_signal_handlers()
        self._stop_event = asyncio.Event()
        
        try:
            await self.start_server()
            
            # 等待停止信号
            await self._stop_event.wait()
            
        except KeyboardInterrupt:
            pass
        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.error(f"❌ Unexpected error: {str(e)}", exc_info=True)
        finally:
            await self.stop_server()


async def main():
    """
    主函数
    """
    server = DevelopmentServer()
    await server.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        print(f"❌ Fatal error: {str(e)}")
        sys.exit(1)