"""Streamable HTTP Transport for MCP 2025-06-18 Protocol."""

import asyncio
import json
import uuid
import time
from typing import Dict, Any, Optional, Callable, Awaitable, Set
from datetime import datetime
import weakref

from aiohttp import web, WSMsgType
from aiohttp.web import Application, Request, Response, WebSocketResponse
from aiohttp.web_ws import WSMsgType as WSType, WSMessage
from aiohttp_cors import setup as cors_setup, ResourceOptions

import logging

def get_logger(name: str) -> logging.Logger:
    """Get logger for the given name"""
    return logging.getLogger(name)

def validate_json_rpc(data: Dict[str, Any]) -> bool:
    """Simple JSON-RPC validation"""
    return (
        isinstance(data, dict) and 
        data.get("jsonrpc") == "2.0" and 
        "method" in data
    )


class StreamableHTTPTransport:
    """Streamable HTTP Transport implementing MCP 2025-06-18 specification."""
    
    def __init__(self, config: Dict[str, Any], message_handler: Callable[[str, Dict[str, Any]], Awaitable[Optional[Dict[str, Any]]]]):
        """Initialize transport.
        
        Args:
            config: Transport configuration
            message_handler: Message handling callback
        """
        self.config = config
        self.message_handler = message_handler
        self.logger = get_logger("streamable_http_transport")
        
        # Transport state
        self.is_running = False
        self.app: Optional[Application] = None
        self.runner: Optional[web.AppRunner] = None
        self.site: Optional[web.TCPSite] = None
        
        # WebSocket connections management
        self.connections: Dict[str, WebSocketResponse] = {}
        self.session_metadata: Dict[str, Dict[str, Any]] = {}
        
        # Configuration
        self.host = config.get("host", "127.0.0.1")
        self.port = config.get("port", 8080)
        self.endpoint_path = config.get("endpoint_path", "/mcp")
        self.session_timeout = config.get("session_timeout", 3600)
        self.allowed_origins = config.get("allowed_origins", ["*"])
        
        # Background tasks
        self._cleanup_task: Optional[asyncio.Task] = None
        
        self.logger.info(
            f"StreamableHTTP transport initialized - host: {self.host}, port: {self.port}, endpoint: {self.endpoint_path}"
        )
    
    async def start(self) -> None:
        """Start the HTTP transport server."""
        if self.is_running:
            self.logger.warning("Transport is already running")
            return
        
        try:
            # Create aiohttp application
            self.app = self._create_app()
            
            # Setup CORS
            self._setup_cors()
            
            # Create runner and start server
            self.runner = web.AppRunner(self.app)
            await self.runner.setup()
            
            self.site = web.TCPSite(
                self.runner, 
                self.host, 
                self.port,
                reuse_address=True,
                reuse_port=False  # Fix: Disable SO_REUSEPORT to prevent multiple bindings
            )
            await self.site.start()
            
            self.is_running = True
            
            # Start session cleanup task (track for graceful shutdown)
            self._cleanup_task = asyncio.create_task(self._session_cleanup_task())
            
            self.logger.info(
                f"StreamableHTTP transport started - host: {self.host}, port: {self.port}, endpoint: {self.endpoint_path}"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to start transport: {str(e)}")
            await self.stop()
            raise
    
    async def stop(self) -> None:
        """Stop the HTTP transport server."""
        if not self.is_running:
            return
        
        self.logger.info("Stopping StreamableHTTP transport...")
        
        try:
            # Signal background loops to exit ASAP
            self.is_running = False

            # Cancel background cleanup task promptly
            if self._cleanup_task is not None:
                try:
                    self._cleanup_task.cancel()
                    await asyncio.wait_for(self._cleanup_task, timeout=1.0)
                except (asyncio.CancelledError, asyncio.TimeoutError):
                    pass
                except Exception as e:
                    self.logger.debug(f"Cleanup task cancel error: {str(e)}")
                finally:
                    self._cleanup_task = None

            # Close all WebSocket connections
            for session_id, ws in list(self.connections.items()):
                try:
                    await asyncio.wait_for(ws.close(), timeout=1.0)
                except (asyncio.TimeoutError, Exception) as e:
                    self.logger.warning(
                        f"Error/timeout closing WebSocket connection - session_id: {session_id}, error: {str(e)}"
                    )
            
            self.connections.clear()
            self.session_metadata.clear()
            
            # Stop server components with timeout to prevent hanging
            if self.site:
                try:
                    await asyncio.wait_for(self.site.stop(), timeout=2.0)
                except asyncio.TimeoutError:
                    self.logger.warning("Site stop timed out, forcing shutdown")
                except Exception as e:
                    self.logger.warning(f"Error stopping site: {str(e)}")
                finally:
                    self.site = None
            
            if self.runner:
                try:
                    await asyncio.wait_for(self.runner.cleanup(), timeout=2.0)
                except asyncio.TimeoutError:
                    self.logger.warning("Runner cleanup timed out, forcing shutdown")
                except Exception as e:
                    self.logger.warning(f"Error cleaning up runner: {str(e)}")
                finally:
                    self.runner = None
            
            self.app = None
            self.is_running = False
            
            self.logger.info("StreamableHTTP transport stopped")
            
        except Exception as e:
            self.logger.error(f"Error during transport shutdown: {str(e)}")
            # Force cleanup even if there were errors
            self.is_running = False
            self.site = None
            self.runner = None
            self.app = None
    
    def _create_app(self) -> Application:
        """Create aiohttp application with routes.
        
        Returns:
            Configured aiohttp application
        """
        app = Application()
        
        # Add routes - MCP 2025-06-18 requires both POST and GET support
        app.router.add_post(self.endpoint_path, self._handle_http_post)
        app.router.add_get(self.endpoint_path, self._handle_http_get)  # Required by spec
        app.router.add_delete(self.endpoint_path, self._handle_http_delete)  # Handle DELETE requests
        app.router.add_options(self.endpoint_path, self._handle_options)  # CORS preflight support
        app.router.add_get("/health", self._handle_health)
        app.router.add_get("/stats", self._handle_stats)
        
        # Add middleware
        app.middlewares.append(self._logging_middleware)
        app.middlewares.append(self._error_middleware)
        
        return app
    
    def _setup_cors(self) -> None:
        """Setup CORS configuration."""
        if not self.app:
            return
        
        # Configure CORS with MCP-specific headers
        cors_config = {
            "*" if "*" in self.allowed_origins else origin: ResourceOptions(
                allow_credentials=True,
                allow_methods=["GET", "POST", "OPTIONS", "DELETE"],
                allow_headers=[
                    "Content-Type", 
                    "Authorization", 
                    "Mcp-Session-Id", 
                    "MCP-Protocol-Version", 
                    "Last-Event-ID", 
                    "X-User-Id",
                    "Accept",
                    "Origin"
                ],
                expose_headers=[
                    "Mcp-Session-Id", 
                    "MCP-Protocol-Version",
                    "Mcp-Session-Status",
                    "Mcp-Session-Capabilities"
                ],
            )
            for origin in self.allowed_origins
        }
        
        cors_setup(self.app, defaults=cors_config)
        
        self.logger.debug(f"CORS configured with allowed_origins: {self.allowed_origins}")
    
    @web.middleware
    async def _logging_middleware(self, request: Request, handler: Callable) -> Response:
        """Logging middleware for HTTP requests."""
        start_time = time.time()
        
        try:
            response = await handler(request)
            
            self.logger.debug(
                f"HTTP request processed - method: {request.method}, path: {request.path}, "
                f"status: {response.status}, duration_ms: {round((time.time() - start_time) * 1000, 2)}, "
                f"remote: {request.remote}, user_agent: {request.headers.get('User-Agent', 'unknown')}"
            )
            
            return response
            
        except Exception as e:
            self.logger.error(
                f"HTTP request failed - method: {request.method}, path: {request.path}, "
                f"duration_ms: {round((time.time() - start_time) * 1000, 2)}, "
                f"error: {str(e)}, remote: {request.remote}"
            )
            raise
    
    @web.middleware
    async def _error_middleware(self, request: Request, handler: Callable) -> Response:
        """Error handling middleware."""
        try:
            return await handler(request)
        except Exception as e:
            self.logger.error(f"Unhandled error in request - error: {str(e)}, path: {request.path}")
            
            # Return JSON error response
            error_response = {
                "jsonrpc": "2.0",
                "error": {
                    "code": -32603,  # Internal error
                    "message": "Internal server error",
                    "data": {"details": str(e)}
                },
                "id": None
            }
            
            return web.json_response(error_response, status=500)
    
    async def _handle_websocket(self, request: Request) -> WebSocketResponse:
        """Handle WebSocket connection for MCP protocol.
        
        Args:
            request: HTTP request
            
        Returns:
            WebSocket response
        """
        ws = WebSocketResponse()
        await ws.prepare(request)
        
        # Generate session ID
        session_id = str(uuid.uuid4())
        
        # Store connection
        self.connections[session_id] = ws
        self.session_metadata[session_id] = {
            "created_at": time.time(),
            "last_activity": time.time(),
            "remote_addr": request.remote,
            "user_agent": request.headers.get("User-Agent", "unknown"),
            "protocol": "websocket"
        }
        
        self.logger.info(
            f"WebSocket connection established - session_id: {session_id}, remote: {request.remote}"
        )
        
        try:
            # Handle messages
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    await self._handle_websocket_message(session_id, msg)
                elif msg.type == WSMsgType.ERROR:
                    self.logger.error(
                        f"WebSocket error - session_id: {session_id}, error: {ws.exception()}"
                    )
                    break
                elif msg.type == WSMsgType.CLOSE:
                    self.logger.info(f"WebSocket closed by client - session_id: {session_id}")
                    break
        
        except Exception as e:
            self.logger.error(
                f"Error in WebSocket handler - session_id: {session_id}, error: {str(e)}"
            )
        
        finally:
            # Cleanup connection
            await self._cleanup_connection(session_id)
        
        return ws
    
    async def _handle_websocket_message(self, session_id: str, msg: WSMessage) -> None:
        """Handle incoming WebSocket message.
        
        Args:
            session_id: Session identifier
            msg: WebSocket message
        """
        try:
            # Update session activity
            if session_id in self.session_metadata:
                self.session_metadata[session_id]["last_activity"] = time.time()
            
            # Parse message
            try:
                message_data = json.loads(msg.data)
            except json.JSONDecodeError as e:
                self.logger.warning(
                    f"Invalid JSON in WebSocket message - session_id: {session_id}, error: {str(e)}"
                )
                await self._send_error_response(
                    session_id,
                    None,
                    -32700,  # Parse error
                    "Invalid JSON"
                )
                return
            
            # Process message through handler
            response = await self.message_handler(session_id, message_data)
            
            # Send response if required
            if response:
                await self._send_websocket_response(session_id, response)
        
        except Exception as e:
            self.logger.error(
                f"Error handling WebSocket message - session_id: {session_id}, error: {str(e)}"
            )
            await self._send_error_response(
                session_id,
                message_data.get("id") if "message_data" in locals() else None,
                -32603,  # Internal error
                f"Internal error: {str(e)}"
            )
    
    async def _handle_http_post(self, request: Request) -> Response:
        """Handle HTTP POST request for single MCP message following 2025-06-18 spec.
        
        Args:
            request: HTTP request
            
        Returns:
            HTTP response
        """
        try:
            # Validate Content-Type header for MCP 2025-06-18 compliance
            content_type = request.headers.get("Content-Type")
            if not content_type or not content_type.startswith("application/json"):
                self.logger.warning(
                    "Invalid or missing Content-Type in HTTP request", 
                    content_type=content_type,
                    remote_addr=request.remote
                )
                return web.json_response({
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32600,
                        "message": "Invalid Request - Content-Type must be application/json",
                        "data": {
                            "received_content_type": content_type or "missing",
                            "expected_content_type": "application/json"
                        }
                    },
                    "id": None
                }, status=400)
            
            # Validate Accept header for MCP 2025-06-18 compliance (optional but recommended)
            accept_header = request.headers.get("Accept", "")
            if accept_header and not ("application/json" in accept_header or "*/*" in accept_header or "application/*" in accept_header):
                self.logger.warning(
                    "Client Accept header doesn't include application/json",
                    accept_header=accept_header,
                    remote_addr=request.remote
                )
                return web.json_response({
                    "jsonrpc": "2.0", 
                    "error": {
                        "code": -32600,
                        "message": "Invalid Request - Accept header must include application/json",
                        "data": {
                            "received_accept": accept_header,
                            "expected_accept": "application/json or */*"
                        }
                    },
                    "id": None
                }, status=406)  # 406 Not Acceptable
            
            # Parse request body
            try:
                message_data = await request.json()
            except Exception as e:
                self.logger.warning(f"Invalid JSON in HTTP request: {str(e)}")
                return web.json_response({
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32700,
                        "message": "Parse error"
                    },
                    "id": None
                }, status=400)
            
            # Get or create session ID for HTTP request
            session_id = request.headers.get("Mcp-Session-Id")
            message_method = message_data.get("method", "")
            
            # Methods that don't require sessions (per MCP 2025-06-18 spec)
            session_free_methods = {"initialize", "ping", "notifications/cancelled"}
            
            # Handle empty or unknown methods more gracefully
            if not message_method:
                # Empty method - likely a malformed request, but allow with temporary session
                self.logger.warning(
                    "Received request with empty method",
                    remote_addr=request.remote,
                    user_agent=request.headers.get("User-Agent", "unknown"),
                    has_session=bool(session_id)
                )
                if not session_id:
                    session_id = f"temp_{uuid.uuid4()}"
            
            # Handle session ID based on request type
            if not session_id:
                if message_method in session_free_methods:
                    if message_method == "initialize":
                        # Create new session for initialize requests
                        session_id = f"http_{uuid.uuid4()}"
                    else:
                        # For ping and notifications, use a temporary session ID
                        session_id = f"temp_{uuid.uuid4()}"
                else:
                    # Non-session-free requests MUST have session ID per MCP spec
                    return web.json_response({
                        "jsonrpc": "2.0",
                        "error": {
                            "code": -32600,
                            "message": "Missing Mcp-Session-Id header for session-required request",
                            "data": {
                                "method": message_method,
                                "requires_session": True,
                                "hint": "Please initialize a session first with 'initialize' method"
                            }
                        },
                        "id": message_data.get("id")
                    }, status=400)
            else:
                # Validate existing session for session-required requests
                if message_method not in session_free_methods and session_id not in self.session_metadata:
                    # Check if it's a temporary session or handle gracefully for unknown methods
                    if session_id.startswith("temp_") or not message_method:
                        # Allow temporary sessions or empty methods to pass through
                        pass
                    else:
                        return web.json_response({
                            "jsonrpc": "2.0",
                            "error": {
                                "code": -32600,
                                "message": "Session not found. Session may have expired after server restart.",
                                "data": {
                                    "session_id": session_id,
                                    "method": message_method,
                                    "requires_initialization": True,
                                    "hint": "Please initialize a new session"
                                }
                            },
                            "id": message_data.get("id")
                        }, status=400)
            
            # Check for MCP-Protocol-Version header (2025-06-18 spec) - required for compliance
            protocol_version = request.headers.get("MCP-Protocol-Version")
            if not protocol_version:
                # For backwards compatibility, allow requests without version header but log warning
                self.logger.warning(f"Request missing MCP-Protocol-Version header - remote: {request.remote}")
                protocol_version = "2025-06-18"  # Default to current spec version
            elif protocol_version not in ["2025-06-18", "2025-03-26", "2024-11-05"]:
                return web.json_response({
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32602,
                        "message": f"Unsupported protocol version: {protocol_version}",
                        "data": {
                            "supported_versions": ["2025-06-18", "2025-03-26", "2024-11-05"],
                            "received_version": protocol_version
                        }
                    },
                    "id": message_data.get("id")
                }, status=400)
            
            # Store/update session metadata
            if session_id not in self.session_metadata:
                self.session_metadata[session_id] = {
                    "created_at": time.time(),
                    "last_activity": time.time(),
                    "remote_addr": request.remote,
                    "user_agent": request.headers.get("User-Agent", "unknown"),
                    "protocol": "http",
                    "protocol_version": protocol_version or "2025-03-26"  # Default for backward compatibility
                }
            else:
                # Update last activity
                self.session_metadata[session_id]["last_activity"] = time.time()
                if protocol_version:
                    self.session_metadata[session_id]["protocol_version"] = protocol_version
            
            try:
                # Process message
                response = await self.message_handler(session_id, message_data)
                
                if response:
                    # Add session ID and protocol version to response headers for client to use
                    resp = web.json_response(response)
                    resp.headers["Content-Type"] = "application/json"
                    resp.headers["Mcp-Session-Id"] = session_id
                    resp.headers["MCP-Protocol-Version"] = protocol_version  # Always include protocol version
                    
                    # Add CORS headers
                    origin = request.headers.get("Origin", "")
                    if "*" in self.allowed_origins or origin in self.allowed_origins:
                        resp.headers["Access-Control-Allow-Origin"] = origin if origin else "*"
                        resp.headers["Access-Control-Allow-Credentials"] = "true"
                        resp.headers["Access-Control-Expose-Headers"] = "Mcp-Session-Id, MCP-Protocol-Version"
                    
                    # Add protocol version header if this is an initialize response
                    if message_data.get("method") == "initialize" and "result" in response:
                        negotiated_version = response["result"].get("protocolVersion", "2025-06-18")
                        resp.headers["MCP-Protocol-Version"] = negotiated_version
                    
                    return resp
                else:
                    # Notification - no response expected
                    resp = web.json_response({}, status=202)  # 202 Accepted for notifications per spec
                    resp.headers["Content-Type"] = "application/json"
                    resp.headers["Mcp-Session-Id"] = session_id
                    resp.headers["MCP-Protocol-Version"] = protocol_version  # Always include protocol version
                    
                    # Add CORS headers for notifications too
                    origin = request.headers.get("Origin", "")
                    if "*" in self.allowed_origins or origin in self.allowed_origins:
                        resp.headers["Access-Control-Allow-Origin"] = origin if origin else "*"
                        resp.headers["Access-Control-Allow-Credentials"] = "true"
                        resp.headers["Access-Control-Expose-Headers"] = "Mcp-Session-Id"
                        
                    return resp
            
            except Exception as e:
                self.logger.error(f"Error processing HTTP message - error: {str(e)}, session_id: {session_id}")
                return web.json_response({
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32603,
                        "message": "Internal error"
                    },
                    "id": message_data.get("id")
                }, status=500)
        
        except Exception as e:
            self.logger.error(f"Error handling HTTP POST: {str(e)}")
            return web.json_response({
                "jsonrpc": "2.0",
                "error": {
                    "code": -32603,
                    "message": "Internal error",
                    "data": {"details": str(e)}
                },
                "id": message_data.get("id") if "message_data" in locals() else None
            }, status=500)
    
    async def _handle_http_get(self, request: Request) -> Response:
        """Handle HTTP GET request for SSE stream following 2025-06-18 spec.
        
        Args:
            request: HTTP request
            
        Returns:
            SSE stream response or 405 Method Not Allowed
        """
        try:
            # Validate Accept header for SSE
            accept_header = request.headers.get("Accept", "")
            if "text/event-stream" not in accept_header:
                return web.json_response({
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32602,
                        "message": "Accept header must include text/event-stream for GET requests"
                    },
                    "id": None
                }, status=400)
            
            # Check for Last-Event-ID header for resumability
            last_event_id = request.headers.get("Last-Event-ID")
            
            # Get or create session ID
            session_id = request.headers.get("Mcp-Session-Id")
            if not session_id:
                # For GET requests without session, return 405 as per spec
                # This indicates server doesn't offer SSE at this endpoint without session
                return web.Response(
                    text="Method Not Allowed - Session required",
                    status=405,
                    headers={"Allow": "POST"}
                )
            
            # Check if session exists and get protocol version
            if session_id not in self.session_metadata:
                return web.json_response({
                    "jsonrpc": "2.0", 
                    "error": {
                        "code": -32600,
                        "message": "Session not found"
                    },
                    "id": None
                }, status=404)
            
            # Get session protocol version for proper SSE response headers
            session_protocol_version = self.session_metadata[session_id].get("protocol_version", "2025-06-18")
            
            # Create SSE response with proper headers (MCP 2025-06-18 compliant)
            response = web.StreamResponse(
                status=200,
                headers={
                    "Content-Type": "text/event-stream",
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Headers": "Cache-Control",
                    "Access-Control-Expose-Headers": "Mcp-Session-Id, MCP-Protocol-Version",
                    "Mcp-Session-Id": session_id,
                    "MCP-Protocol-Version": session_protocol_version,
                    "X-Accel-Buffering": "no"  # Disable nginx buffering
                }
            )
            
            await response.prepare(request)
            
            # Send initial keep-alive (MCP 2025-06-18 compliant SSE format)
            await response.write(b": keepalive\n\n")
            
            # Protocol version specific initialization
            if session_protocol_version == "2024-11-05":
                # For 2024-11-05 clients (like VS Code), minimal initialization
                # They expect traditional HTTP+SSE behavior and request tools/list immediately
                self.logger.debug(f"2024-11-05 client detected, using minimal SSE initialization")
                
            elif session_protocol_version in ["2025-06-18", "2025-03-26"]:
                # For 2025-06-18 clients (like Cursor), send explicit Streamable HTTP notifications
                # Send MCP initialized notification (may be required for 2025-06-18 compliance)
                initialized_event = {
                    "jsonrpc": "2.0",
                    "method": "notifications/initialized",
                    "params": {}
                }
                
                # Send as SSE data event with ID (for client resumability)
                event_data = f"id: init-{int(time.time())}\ndata: {json.dumps(initialized_event)}\n\n"
                await response.write(event_data.encode())
                self.logger.debug(f"Sent notifications/initialized for 2025-06-18 client")
                
            # Send server ready event (for all clients that may need explicit ready signal)
            server_ready_event = {
                "jsonrpc": "2.0",
                "method": "notifications/ready", 
                "params": {
                    "serverStatus": "ready",
                    "timestamp": datetime.utcnow().isoformat()
                }
            }
            
            # Send as SSE data event with ID
            import time
            ready_event_data = f"id: ready-{int(time.time())}\ndata: {json.dumps(server_ready_event)}\n\n"
            await response.write(ready_event_data.encode())
            
            self.logger.info(
                f"SSE stream established with ready notification - session_id: {session_id}, last_event_id: {last_event_id}"
            )
            
            # Keep connection alive (basic implementation)
            # In a full implementation, this would handle server-to-client messages
            try:
                # Use proper connection status check
                connection_alive = True
                keepalive_count = 0
                
                while connection_alive and keepalive_count < 10:  # Limit to 5 minutes
                    await asyncio.sleep(30)  # Send keepalive every 30s
                    try:
                        # Check if connection is still alive by attempting to write (MCP 2025-06-18 compliant)
                        await response.write(b": keepalive\n\n")
                        keepalive_count += 1
                    except (ConnectionResetError, ConnectionAbortedError):
                        connection_alive = False
                        break
                    except Exception as e:
                        self.logger.debug(f"SSE keepalive write failed: {e}")
                        connection_alive = False
                        break
            except asyncio.CancelledError:
                pass
            except Exception as e:
                self.logger.error(f"SSE stream error - session_id: {session_id}, error: {str(e)}")
            
            return response
            
        except Exception as e:
            self.logger.error(f"Error handling HTTP GET: {str(e)}")
            return web.json_response({
                "jsonrpc": "2.0",
                "error": {
                    "code": -32603,
                    "message": "Internal error"
                },
                "id": None
            }, status=500)
    
    async def _handle_options(self, request: Request) -> Response:
        """Handle OPTIONS request for CORS preflight.
        
        Args:
            request: HTTP request
            
        Returns:
            CORS response with allowed headers and methods
        """
        # CORS preflight response
        origin = request.headers.get("Origin", "")
        
        # Check if origin is allowed
        is_allowed = "*" in self.allowed_origins or origin in self.allowed_origins
        
        if not is_allowed:
            # Check for wildcard matches or port variations
            for allowed_origin in self.allowed_origins:
                if allowed_origin == "*":
                    is_allowed = True
                    break
                elif origin.startswith("http://localhost:") or origin.startswith("https://localhost:"):
                    if "localhost" in allowed_origin or "*" in self.allowed_origins:
                        is_allowed = True
                        break
        
        headers = {
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS, DELETE",
            "Access-Control-Allow-Headers": "Content-Type, Authorization, Mcp-Session-Id, MCP-Protocol-Version, Last-Event-ID, X-User-Id, Accept, Origin",
            "Access-Control-Expose-Headers": "Mcp-Session-Id, MCP-Protocol-Version, Mcp-Session-Status, Mcp-Session-Capabilities",
            "Access-Control-Max-Age": "3600"
        }
        
        if is_allowed:
            headers["Access-Control-Allow-Origin"] = origin if origin else "*"
            headers["Access-Control-Allow-Credentials"] = "true"
        
        self.logger.debug(
            "CORS preflight handled",
            origin=origin,
            allowed=is_allowed,
            allowed_origins=self.allowed_origins[:5]  # Show first 5 for logging
        )
        
        return web.Response(
            status=200 if is_allowed else 403,
            headers=headers
        )
    
    async def _handle_http_delete(self, request: Request) -> Response:
        """Handle HTTP DELETE request for session cleanup or resource deletion.
        
        Args:
            request: HTTP request
            
        Returns:
            HTTP response
        """
        try:
            # Get session ID from header
            session_id = request.headers.get("Mcp-Session-Id")
            
            if not session_id:
                return web.json_response({
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32600,
                        "message": "Missing Mcp-Session-Id header for DELETE request"
                    },
                    "id": None
                }, status=400)
            
            # Check if session exists and get protocol version
            if session_id not in self.session_metadata:
                return web.json_response({
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32600,
                        "message": "Session not found",
                        "data": {"session_id": session_id}
                    },
                    "id": None
                }, status=404)
            
            # Get session protocol version for consistent response headers
            session_protocol_version = self.session_metadata[session_id].get("protocol_version", "2025-06-18")
            
            # Clean up the session
            await self._cleanup_connection(session_id)
            
            self.logger.info(
                f"Session deleted via DELETE request - session_id: {session_id}, remote_addr: {request.remote}"
            )
            
            # Return success response with protocol version header
            response = web.json_response({
                "jsonrpc": "2.0",
                "result": {
                    "status": "deleted",
                    "session_id": session_id
                },
                "id": None
            }, status=200)
            
            # Add protocol version header for consistency
            response.headers["MCP-Protocol-Version"] = session_protocol_version
            
            # Add CORS headers
            origin = request.headers.get("Origin", "")
            if "*" in self.allowed_origins or origin in self.allowed_origins:
                response.headers["Access-Control-Allow-Origin"] = origin if origin else "*"
                response.headers["Access-Control-Allow-Credentials"] = "true"
            
            return response
            
        except Exception as e:
            self.logger.error(f"Error handling HTTP DELETE: {str(e)}")
            return web.json_response({
                "jsonrpc": "2.0",
                "error": {
                    "code": -32603,
                    "message": "Internal error",
                    "data": {"details": str(e)}
                },
                "id": None
            }, status=500)
    
    async def _handle_health(self, request: Request) -> Response:
        """Handle health check endpoint.
        
        Args:
            request: HTTP request
            
        Returns:
            Health status response
        """
        health_data = {
            "status": "healthy" if self.is_running else "unhealthy",
            "timestamp": datetime.utcnow().isoformat(),
            "active_connections": len(self.connections),
            "transport": "streamable_http",
            "uptime_seconds": time.time() - getattr(self, "_start_time", time.time())
        }
        
        return web.json_response(health_data)
    
    async def _handle_stats(self, request: Request) -> Response:
        """Handle statistics endpoint.
        
        Args:
            request: HTTP request
            
        Returns:
            Statistics response
        """
        stats_data = {
            "transport": "streamable_http",
            "is_running": self.is_running,
            "active_connections": len(self.connections),
            "total_sessions": len(self.session_metadata),
            "config": {
                "host": self.host,
                "port": self.port,
                "endpoint_path": self.endpoint_path,
                "session_timeout": self.session_timeout
            },
            "connections": {
                session_id: {
                    "created_at": datetime.fromtimestamp(metadata["created_at"]).isoformat(),
                    "last_activity": datetime.fromtimestamp(metadata["last_activity"]).isoformat(),
                    "remote_addr": metadata.get("remote_addr"),
                    "protocol": metadata.get("protocol", "unknown")
                }
                for session_id, metadata in self.session_metadata.items()
            }
        }
        
        return web.json_response(stats_data)
    
    async def _send_websocket_response(self, session_id: str, response: Dict[str, Any]) -> None:
        """Send response through WebSocket connection.
        
        Args:
            session_id: Session identifier
            response: Response data
        """
        ws = self.connections.get(session_id)
        if not ws or ws.closed:
            self.logger.warning(
                f"Cannot send response - WebSocket connection closed - session_id: {session_id}"
            )
            return
        
        try:
            await ws.send_str(json.dumps(response))
        except Exception as e:
            self.logger.error(
                f"Failed to send WebSocket response - session_id: {session_id}, error: {str(e)}"
            )
            # Connection might be broken, clean it up
            await self._cleanup_connection(session_id)
    
    async def _send_error_response(self, session_id: str, message_id: Optional[Any], 
                                 code: int, message: str) -> None:
        """Send error response.
        
        Args:
            session_id: Session identifier
            message_id: Original message ID
            code: Error code
            message: Error message
        """
        error_response = {
            "jsonrpc": "2.0",
            "error": {
                "code": code,
                "message": message
            },
            "id": message_id
        }
        
        await self._send_websocket_response(session_id, error_response)
    
    async def _cleanup_connection(self, session_id: str) -> None:
        """Clean up connection resources.
        
        Args:
            session_id: Session identifier
        """
        # Remove from connections
        if session_id in self.connections:
            ws = self.connections.pop(session_id)
            if not ws.closed:
                try:
                    await ws.close()
                except Exception as e:
                    self.logger.debug(f"Error closing WebSocket: {str(e)}")
        
        # Remove metadata
        metadata = self.session_metadata.pop(session_id, None)
        
        if metadata:
            duration = time.time() - metadata["created_at"]
            self.logger.info(
                f"Connection cleaned up - session_id: {session_id}, "
                f"duration_seconds: {round(duration, 2)}, protocol: {metadata.get('protocol', 'unknown')}"
            )
    
    async def _session_cleanup_task(self) -> None:
        """Background task to cleanup expired sessions."""
        while self.is_running:
            try:
                current_time = time.time()
                expired_sessions = []
                
                # Find expired sessions
                for session_id, metadata in self.session_metadata.items():
                    if current_time - metadata["last_activity"] > self.session_timeout:
                        expired_sessions.append(session_id)
                
                # Cleanup expired sessions
                for session_id in expired_sessions:
                    await self._cleanup_connection(session_id)
                
                if expired_sessions:
                    self.logger.info(f"Cleaned up {len(expired_sessions)} expired sessions")
                
                # Sleep before next cleanup
                await asyncio.sleep(300)  # Check every 5 minutes
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Error in session cleanup task: {str(e)}")
                await asyncio.sleep(60)  # Wait before retrying
    
    def get_connection_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get connection information.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Connection information or None if not found
        """
        metadata = self.session_metadata.get(session_id)
        if not metadata:
            return None
        
        return {
            "session_id": session_id,
            "is_connected": session_id in self.connections,
            "protocol": metadata.get("protocol", "unknown"),
            "created_at": datetime.fromtimestamp(metadata["created_at"]).isoformat(),
            "last_activity": datetime.fromtimestamp(metadata["last_activity"]).isoformat(),
            "remote_addr": metadata.get("remote_addr"),
            "user_agent": metadata.get("user_agent", "unknown"),
            "duration": time.time() - metadata["created_at"]
        }