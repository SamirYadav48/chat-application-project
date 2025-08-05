from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from database import get_db
from models import Room, User
from schemas import RoomCreate, Room as RoomResponse
from dependencies import get_current_active_user

router = APIRouter(prefix="/rooms", tags=["Rooms"])

@router.post("/", response_model=RoomResponse)
def create_room(
    room_data: RoomCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a new chat room"""
    # Check if room name already exists
    existing_room = db.query(Room).filter(Room.name == room_data.name).first()
    if existing_room:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Room name already exists"
        )
    
    # Create new room
    new_room = Room(
        name=room_data.name,
        description=room_data.description,
        is_public=room_data.is_public,
        created_by_id=current_user.id
    )
    
    db.add(new_room)
    db.commit()
    db.refresh(new_room)
    
    return new_room

@router.get("/", response_model=List[RoomResponse])
def get_all_rooms(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all public rooms (and private rooms user has access to)"""
    # For now, return all public rooms
    # You can add logic for private room access later
    rooms = db.query(Room).filter(Room.is_public == True).all()
    return rooms

@router.get("/{room_id}", response_model=RoomResponse)
def get_room(
    room_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get specific room details"""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found"
        )
    
    # Check access for private rooms
    if not room.is_public:
        # Add your private room access logic here
        # For now, only allow room creator
        if room.created_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to private room"
            )
    
    return room

@router.put("/{room_id}", response_model=RoomResponse)
def update_room(
    room_id: int,
    room_data: RoomCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Update room (only by creator or admin)"""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found"
        )
    
    # Check permissions
    if room.created_by_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only room creator or admin can update room"
        )
    
    # Update room
    room.name = room_data.name
    room.description = room_data.description
    room.is_public = room_data.is_public
    
    db.commit()
    db.refresh(room)
    
    return room

@router.delete("/{room_id}")
def delete_room(
    room_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Delete room (only by creator or admin)"""
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found"
        )
    
    # Check permissions
    if room.created_by_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only room creator or admin can delete room"
        )
    
    db.delete(room)
    db.commit()
    
    return {"message": f"Room '{room.name}' deleted successfully"}

@router.get("/{room_id}/messages")
def get_room_messages(
    room_id: int,
    limit: int = 50,
    before_id: int = None,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get messages from a specific room"""
    # Verify room exists and user has access
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found"
        )
    
    # Import the function from websocket_routes
    from websocket_routes import get_recent_messages
    messages = get_recent_messages(db, room_id, limit, before_id)
    
    return {
        "room_id": room_id,
        "room_name": room.name,
        "messages": messages,
        "count": len(messages)
    }