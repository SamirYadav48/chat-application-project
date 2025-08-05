from datetime import datetime
from typing import Dict, List, Set
from fastapi import WebSocket
from models import User
import asyncio
import json
import logging

logger = logging.getLogger(__name__)

class ConnectionManager:
    def __init__(self):
        # Dictionary to store connections by room_id
        self.active_connections: Dict[int, List[Dict]] = {}
        # Set to track all connected websockets for cleanup
        self.all_connections: Set[WebSocket] = set()
    
    async def connect(self, websocket: WebSocket, room_id: int, user: User):
        """Accept WebSocket connection and add to room"""
        await websocket.accept()
        
        # Initialize room if it doesn't exist
        if room_id not in self.active_connections:
            self.active_connections[room_id] = []
        
        # Add connection to room
        connection_info = {
            "websocket": websocket,
            "user": user,
            "room_id": room_id
        }
        
        self.active_connections[room_id].append(connection_info)
        self.all_connections.add(websocket)
        
        logger.info(f"User {user.username} connected to room {room_id}")
        
        # Notify room about new user
        await self.broadcast_to_room(
            room_id, 
            {
                "type": "user_joined",
                "message": f"{user.username} joined the room",
                "user": user.username,
                "timestamp": str(datetime.utcnow())
            },
            exclude_websocket=websocket
        )
    
    def disconnect(self, websocket: WebSocket):
        """Remove WebSocket connection"""
        self.all_connections.discard(websocket)
        
        # Find and remove from room
        for room_id, connections in self.active_connections.items():
            for connection in connections[:]:  # Create a copy to iterate safely
                if connection["websocket"] == websocket:
                    connections.remove(connection)
                    user = connection["user"]
                    logger.info(f"User {user.username} disconnected from room {room_id}")
                    
                    # Notify room about user leaving
                    asyncio.create_task(
                        self.broadcast_to_room(
                            room_id,
                            {
                                "type": "user_left", 
                                "message": f"{user.username} left the room",
                                "user": user.username,
                                "timestamp": str(datetime.utcnow())
                            }
                        )
                    )
                    break
            
            # Clean up empty rooms
            if not connections:
                del self.active_connections[room_id]
                break
    
    async def send_personal_message(self, message: dict, websocket: WebSocket):
        """Send message to specific WebSocket"""
        try:
            await websocket.send_text(json.dumps(message))
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")
            self.disconnect(websocket)
    
    async def broadcast_to_room(self, room_id: int, message: dict, exclude_websocket: WebSocket = None):
        """Broadcast message to all connections in a room"""
        if room_id not in self.active_connections:
            return
        
        disconnected = []
        for connection in self.active_connections[room_id]:
            websocket = connection["websocket"]
            
            # Skip excluded websocket (usually the sender)
            if exclude_websocket and websocket == exclude_websocket:
                continue
                
            try:
                await websocket.send_text(json.dumps(message))
            except Exception as e:
                logger.error(f"Error broadcasting to websocket: {e}")
                disconnected.append(websocket)
        
        # Clean up disconnected websockets
        for ws in disconnected:
            self.disconnect(ws)
    
    def get_room_users(self, room_id: int) -> List[str]:
        """Get list of users in a room"""
        if room_id not in self.active_connections:
            return []
        
        return [conn["user"].username for conn in self.active_connections[room_id]]
    
    def get_user_count(self, room_id: int) -> int:
        """Get number of users in a room"""
        if room_id not in self.active_connections:
            return 0
        return len(self.active_connections[room_id])

# Create global connection manager instance
manager = ConnectionManager()
