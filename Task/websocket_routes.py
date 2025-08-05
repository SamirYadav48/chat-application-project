from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict
import json
from datetime import datetime
from database import get_db, SessionLocal
from models import Message, Room, User
from websocket_auth import authenticate_websocket
from connection_manager import manager  # <-- Import the global connection manager
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter()

def get_recent_messages(db: Session, room_id: int, limit: int = 50, before_id: int = None):
    """Fetch recent messages from database with cursor-based pagination"""
    query = db.query(Message).filter(Message.room_id == room_id)
    
    if before_id:
        query = query.filter(Message.id < before_id)
    
    messages = query.order_by(Message.id.desc()).limit(limit).all()
    
    # Convert to list of dictionaries
    message_list = []
    for msg in messages:
        message_list.append({
            "id": msg.id,
            "content": msg.content,
            "user_id": msg.user_id,
            "username": msg.user.username,
            "room_id": msg.room_id,
            "created_at": msg.created_at.isoformat(),
            "type": "message"
        })
    
    # Return in chronological order (oldest first)
    return list(reversed(message_list))

def save_message(db: Session, content: str, user_id: int, room_id: int) -> Message:
    """Save message to database"""
    db_message = Message(
        content=content,
        user_id=user_id,
        room_id=room_id
    )
    db.add(db_message)
    db.commit()
    db.refresh(db_message)
    return db_message

def verify_room_access(db: Session, room_id: int, user: User) -> Room:
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        logger.error(f"Room with id {room_id} not found.")
        raise ValueError("Room not found")
    
    if not room.is_public:
        # Example: only allow creator or admin for now
        if room.created_by_id != user.id and user.role != "admin":
            logger.error(f"Access denied to room {room_id} for user {user.username}.")
            raise ValueError("Access denied to private room")
    
    logger.info(f"User {user.username} granted access to room {room_id}.")
    return room

@router.websocket("/ws/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket, 
    room_id: int,
    token: str = Query(..., description="JWT token for authentication")
):
    """WebSocket endpoint for chat functionality"""
    db = SessionLocal()
    
    try:
        # Authenticate user
        user = await authenticate_websocket(token)
        
        # Verify room access
        room = verify_room_access(db, room_id, user)
        
        # Connect user to room using the imported manager
        await manager.connect(websocket, room_id, user)
        
        # Send welcome message to connected user
        welcome_message = {
            "type": "welcome",
            "message": f"Welcome to the room '{room.name}', {user.username}!",
            "online_users": manager.get_room_users(room_id),
            "timestamp": datetime.utcnow().isoformat()
        }
        await manager.send_personal_message(welcome_message, websocket)
        
        # Broadcast user joined to others in room
        await manager.broadcast_to_room(
            room_id,
            {
                "type": "welcome",
                "message": f"User {user.username} joined the room.",
                "online_users": manager.get_room_users(room_id)
            },
            exclude_websocket=websocket
        )
       
        # Receive and handle messages
        while True:
            data = await websocket.receive_text()
            
            try:
                message_data = json.loads(data)
                message_type = message_data.get("type", "message")
                
                if message_type == "message":
                    content = message_data.get("message", "").strip()
                    if content:
                        # Save message to DB
                        saved_message = save_message(db, content, user.id, room_id)
                        
                        # Broadcast message to room
                        broadcast_data = {
                            "type": "message",
                            "id": saved_message.id,
                            "content": saved_message.content,
                            "user_id": user.id,
                            "username": user.username,
                            "room_id": room_id,
                            "created_at": saved_message.created_at.isoformat()
                        }
                        await manager.broadcast_to_room(room_id, broadcast_data)
                
                elif message_type == "typing":
                    typing_data = {
                        "type": "typing",
                        "username": user.username,
                        "is_typing": message_data.get("is_typing", False)
                    }
                    # Broadcast typing indicator except sender
                    await manager.broadcast_to_room(room_id, typing_data, exclude_websocket=websocket)
                    
                else:
                    # Unknown message type: ignore or handle accordingly
                    pass
                
            except json.JSONDecodeError:
                error_message = {
                    "type": "error",
                    "message": "Invalid JSON format"
                }
                await manager.send_personal_message(error_message, websocket)
            
    except ValueError as ve:
        # Room not found or access denied
        await websocket.close(code=1008, reason=str(ve))
    except WebSocketDisconnect:
        logger.info(f"User {user.username} disconnected from room {room_id}")
    except Exception as e:
        logger.error(f"Error in websocket_endpoint: {e}", exc_info=True)
        await websocket.close(code=1008, reason="Internal server error")
    finally:
        # Clean up connections and DB session
        manager.disconnect(websocket)
        db.close()

@router.get("/rooms/{room_id}/messages")
async def get_room_messages(
    room_id: int,
    limit: int = 50,
    before_id: int = None,
    db: Session = Depends(get_db)
):
    """REST endpoint to get room messages (for initial loading or debugging)"""
    try:
        messages = get_recent_messages(db, room_id, limit, before_id)
        return {
            "room_id": room_id,
            "messages": messages,
            "count": len(messages)
        }
    except Exception as e:
        logger.error(f"Error fetching messages: {e}")
        raise HTTPException(status_code=500, detail="Error fetching messages")
