from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from models import User, Room, Message
from schemas import UserCreate, UserUpdate, RoomCreate, MessageCreate
from passlib.context import CryptContext
from datetime import datetime
from typing import Optional, List

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# User CRUD operations
def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_user(db: Session, user_id: int):
    return db.query(User).filter(User.id == user_id).first()

def get_user_by_username(db: Session, username: str):
    return db.query(User).filter(User.username == username).first()

def get_user_by_email(db: Session, email: str):
    return db.query(User).filter(User.email == email).first()

def get_users(db: Session, skip: int = 0, limit: int = 100):
    return db.query(User).offset(skip).limit(limit).all()

def create_user(db: Session, user: UserCreate):
    hashed_password = get_password_hash(user.password)
    db_user = User(
        username=user.username,
        email=user.email,
        hashed_password=hashed_password,
        full_name=user.full_name,
        role=user.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def update_user(db: Session, user_id: int, user_update: UserUpdate):
    db_user = db.query(User).filter(User.id == user_id).first()
    if db_user:
        update_data = user_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_user, field, value)
        db.commit()
        db.refresh(db_user)
    return db_user

# Room CRUD operations
def get_room(db: Session, room_id: int):
    return db.query(Room).filter(Room.id == room_id).first()

def get_rooms(db: Session, skip: int = 0, limit: int = 100):
    return db.query(Room).offset(skip).limit(limit).all()

def create_room(db: Session, room: RoomCreate, created_by_id: int):
    db_room = Room(**room.dict(), created_by_id=created_by_id)
    db.add(db_room)
    db.commit()
    db.refresh(db_room)
    return db_room

# Message CRUD operations
def get_message(db: Session, message_id: int):
    return db.query(Message).filter(Message.id == message_id).first()

def get_messages_by_room(db: Session, room_id: int, skip: int = 0, limit: int = 100):
    return db.query(Message).filter(Message.room_id == room_id)\
                            .order_by(Message.created_at.desc())\
                            .offset(skip).limit(limit).all()

def create_message(db: Session, message: MessageCreate, user_id: int):
    db_message = Message(**message.dict(), user_id=user_id)
    db.add(db_message)
    db.commit()
    db.refresh(db_message)
    return db_message

def get_messages_count_by_room(db: Session):
    """Get message count per room"""
    return db.query(Room.name, func.count(Message.id).label('message_count'))\
             .outerjoin(Message)\
             .group_by(Room.id, Room.name)\
             .all()

def get_user_activity(db: Session, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None):
    """Get user activity with optional date filters"""
    query = db.query(
        User.username,
        func.count(Message.id).label('messages_sent')
    ).outerjoin(Message)
    
    if start_date:
        query = query.filter(Message.created_at >= start_date)
    if end_date:
        query = query.filter(Message.created_at <= end_date)
    
    return query.group_by(User.id, User.username).all()
