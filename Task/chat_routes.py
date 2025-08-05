import os
import json
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, status
from jose import JWTError, jwt

router = APIRouter(prefix="/chat", tags=["Chat"])

# JWT Configuration (same as your auth setup)
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-this-in-production")
ALGORITHM = "HS256"

def verify_websocket_token(token: str):
    """Verify JWT token for WebSocket connections"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None:
            return None
        return {
            "username": username,
            "role": role
        }
    except JWTError:
        return None

# Connection Manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[dict] = []

    async def connect(self, websocket: WebSocket, user_data: dict):
        await websocket.accept()
        connection_info = {
            "websocket": websocket,
            "user_data": user_data
        }
        self.active_connections.append(connection_info)
        
        # Notify others that user joined
        await self.broadcast_system_message(f"{user_data['username']} joined the chat")

    def disconnect(self, websocket: WebSocket):
        for connection in self.active_connections:
            if connection["websocket"] == websocket:
                user_data = connection["user_data"]
                self.active_connections.remove(connection)
                return user_data
        return None

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast_message(self, message: str, sender_username: str):
        """Broadcast user message to all connected clients"""
        message_data = {
            "type": "user_message",
            "username": sender_username,
            "message": message,
            "timestamp": datetime.utcnow().isoformat()
        }
        await self._send_to_all(json.dumps(message_data))

    async def broadcast_system_message(self, message: str):
        """Broadcast system message to all connected clients"""
        message_data = {
            "type": "system_message",
            "message": message,
            "timestamp": datetime.utcnow().isoformat()
        }
        await self._send_to_all(json.dumps(message_data))

    async def _send_to_all(self, message: str):
        """Send message to all connected clients"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection["websocket"].send_text(message)
            except:
                # Connection is broken, mark for removal
                disconnected.append(connection)
        
        # Remove disconnected clients
        for connection in disconnected:
            self.active_connections.remove(connection)

    def get_online_users(self):
        """Get list of online users"""
        return [conn["user_data"]["username"] for conn in self.active_connections]

# Global connection manager instance
manager = ConnectionManager()

# WebSocket endpoint
@router.websocket("/ws/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket, 
    token: Optional[str] = Query(None)
):
    # Authenticate the WebSocket connection
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Token required")
        return
    
    user_data = verify_websocket_token(token)
    if not user_data:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
        return

    # Accept the connection
    await manager.connect(websocket, user_data)
    
    # Send welcome message to the user
    welcome_message = {
        "type": "welcome",
        "message": f"Welcome to the chat, {user_data['username']}!",
        "online_users": manager.get_online_users()
    }
    await manager.send_personal_message(json.dumps(welcome_message), websocket)

    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            
            try:
                message_data = json.loads(data)
                message_type = message_data.get("type", "message")
                
                if message_type == "message":
                    # Regular chat message
                    message_content = message_data.get("message", "").strip()
                    if message_content:
                        await manager.broadcast_message(message_content, user_data["username"])
                
                elif message_type == "typing":
                    # Typing indicator (optional feature)
                    typing_data = {
                        "type": "typing",
                        "username": user_data["username"],
                        "is_typing": message_data.get("is_typing", False)
                    }
                    # Send to all except sender
                    for connection in manager.active_connections:
                        if connection["websocket"] != websocket:
                            try:
                                await connection["websocket"].send_text(json.dumps(typing_data))
                            except:
                                pass
                
            except json.JSONDecodeError:
                # Invalid JSON, send error message to user
                error_message = {
                    "type": "error",
                    "message": "Invalid message format"
                }
                await manager.send_personal_message(json.dumps(error_message), websocket)
            
    except WebSocketDisconnect:
        # Handle user disconnect
        user_data = manager.disconnect(websocket)
        if user_data:
            await manager.broadcast_system_message(f"{user_data['username']} left the chat")

# REST endpoint to get online users (optional)
@router.get("/online-users")
async def get_online_users():
    """Get list of currently online users"""
    return {
        "online_users": manager.get_online_users(),
        "count": len(manager.active_connections)
    }