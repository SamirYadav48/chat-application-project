from typing import Optional
from fastapi import WebSocketException, status
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from database import SessionLocal
from models import User
from auth import SECRET_KEY, ALGORITHM

def get_user_from_token(token: str) -> Optional[User]:
    """Get user from JWT token for WebSocket authentication"""
    print(f"Getting user from token: {token[:20]}...")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        print(f"Token payload: {payload}")
        username: str = payload.get("sub")
        if username is None:
            print("No username in payload")
            return None
        
        # Create database session
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.username == username).first()
            if user:
                print(f"Found user: {user.username}, active: {user.is_active}")
            else:
                print(f"User {username} not found in database")
            return user
        finally:
            db.close()
    except JWTError as e:
        print(f"JWT Error in get_user_from_token: {e}")
        return None

async def authenticate_websocket(token: str) -> User:
    """Authenticate WebSocket connection with JWT token"""
    print(f"=== WebSocket Authentication ===")
    user = get_user_from_token(token)
    
    if user is None:
        print("❌ User is None - invalid token or user not found")
        raise WebSocketException(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Invalid authentication token"
        )
    
    if not user.is_active:
        print(f"❌ User {user.username} is inactive")
        raise WebSocketException(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="User account is inactive"
        )
    
    print(f"✅ Authentication successful for {user.username}")
    return user