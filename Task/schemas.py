from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional, List


class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: "User"  


class TokenData(BaseModel):
    username: Optional[str] = None
    role: Optional[str] = None


class UserBase(BaseModel):
    username: str
    email: EmailStr
    full_name: Optional[str] = None
    role: str = "user"

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None

class User(UserBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


UserResponse = User


class RoomBase(BaseModel):
    name: str
    description: Optional[str] = None
    is_public: bool = True

class RoomCreate(RoomBase):
    pass

class Room(RoomBase):
    id: int
    created_by_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class MessageBase(BaseModel):
    content: str

class MessageCreate(MessageBase):
    room_id: int

class Message(MessageBase):
    id: int
    user_id: int
    room_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    user: User
    room: Room
    
    class Config:
        from_attributes = True