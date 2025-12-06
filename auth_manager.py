"""
Authentication Manager for Multi-Agent AI Recovery System
Handles user authentication, session management, and security
"""

import hashlib
import secrets
import time
from datetime import datetime, timedelta
from typing import Dict, Optional, Set
import json
import os

class AuthManager:
    def __init__(self):
        self.sessions: Dict[str, dict] = {}
        self.failed_attempts: Dict[str, list] = {}
        self.blocked_ips: Set[str] = set()
        self.session_timeout = 3600  # 1 hour
        self.max_failed_attempts = 5
        self.block_duration = 900  # 15 minutes
        self.enforce_ip_lock = os.getenv("ENFORCE_IP_LOCK", "false").lower() == "true"
        
        # Default admin credentials (in production, use environment variables)
        self.users = {
            "admin": {
                "password_hash": self._hash_password("AirlineRecovery2025!"),
                "role": "admin",
                "created_at": datetime.now().isoformat()
            }
        }
        
        # Load users from file if exists
        self._load_users()
    
    def _hash_password(self, password: str) -> str:
        """Hash password with salt using SHA-256"""
        salt = "airline_recovery_salt_2025"
        return hashlib.sha256((password + salt).encode()).hexdigest()
    
    def _load_users(self):
        """Load users from file if exists"""
        try:
            if os.path.exists("users.json"):
                with open("users.json", "r") as f:
                    loaded_users = json.load(f)
                    self.users.update(loaded_users)
        except Exception as e:
            print(f"Warning: Could not load users file: {e}")
    
    def _save_users(self):
        """Save users to file"""
        try:
            with open("users.json", "w") as f:
                json.dump(self.users, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save users file: {e}")
    
    def is_ip_blocked(self, ip_address: str) -> bool:
        """Check if IP address is temporarily blocked"""
        if ip_address in self.blocked_ips:
            # Check if block period has expired
            if ip_address in self.failed_attempts:
                last_attempt = self.failed_attempts[ip_address][-1]
                if time.time() - last_attempt > self.block_duration:
                    self.blocked_ips.remove(ip_address)
                    del self.failed_attempts[ip_address]
                    return False
            return True
        return False
    
    def record_failed_attempt(self, ip_address: str):
        """Record failed login attempt and block if necessary"""
        current_time = time.time()
        
        if ip_address not in self.failed_attempts:
            self.failed_attempts[ip_address] = []
        
        # Remove attempts older than block duration
        self.failed_attempts[ip_address] = [
            attempt for attempt in self.failed_attempts[ip_address]
            if current_time - attempt < self.block_duration
        ]
        
        # Add current attempt
        self.failed_attempts[ip_address].append(current_time)
        
        # Block if too many attempts
        if len(self.failed_attempts[ip_address]) >= self.max_failed_attempts:
            self.blocked_ips.add(ip_address)
    
    def authenticate(self, username: str, password: str, ip_address: str) -> Optional[dict]:
        """Authenticate user and return session info"""
        
        # Check if IP is blocked
        if self.is_ip_blocked(ip_address):
            return None
        
        # Check credentials
        if username in self.users:
            user = self.users[username]
            if user["password_hash"] == self._hash_password(password):
                # Clear failed attempts on successful login
                if ip_address in self.failed_attempts:
                    del self.failed_attempts[ip_address]
                if ip_address in self.blocked_ips:
                    self.blocked_ips.remove(ip_address)
                
                # Create session
                session_token = secrets.token_urlsafe(32)
                session_data = {
                    "username": username,
                    "role": user["role"],
                    "created_at": time.time(),
                    "ip_address": ip_address,
                    "last_activity": time.time()
                }
                
                self.sessions[session_token] = session_data
                return {
                    "token": session_token,
                    "username": username,
                    "role": user["role"]
                }
        
        # Record failed attempt
        self.record_failed_attempt(ip_address)
        return None
    
    def validate_session(self, session_token: str, ip_address: str) -> Optional[dict]:
        """Validate session token and return user info"""
        if not session_token or session_token not in self.sessions:
            return None
        
        session = self.sessions[session_token]
        current_time = time.time()
        
        # Check if session expired
        if current_time - session["last_activity"] > self.session_timeout:
            del self.sessions[session_token]
            return None
        
        # Optional IP address consistency check (disabled by default for proxy environments)
        if self.enforce_ip_lock and session["ip_address"] != ip_address:
            del self.sessions[session_token]
            return None
        
        # Update last activity
        session["last_activity"] = current_time
        
        return {
            "username": session["username"],
            "role": session["role"]
        }
    
    def logout(self, session_token: str):
        """Logout user by removing session"""
        if session_token in self.sessions:
            del self.sessions[session_token]
    
    def cleanup_expired_sessions(self):
        """Remove expired sessions (call periodically)"""
        current_time = time.time()
        expired_tokens = []
        
        for token, session in self.sessions.items():
            if current_time - session["last_activity"] > self.session_timeout:
                expired_tokens.append(token)
        
        for token in expired_tokens:
            del self.sessions[token]
    
    def get_session_info(self) -> dict:
        """Get current session statistics"""
        self.cleanup_expired_sessions()
        return {
            "active_sessions": len(self.sessions),
            "blocked_ips": len(self.blocked_ips),
            "total_users": len(self.users)
        }
    
    def add_user(self, username: str, password: str, role: str = "user") -> bool:
        """Add new user (admin only)"""
        if username in self.users:
            return False
        
        self.users[username] = {
            "password_hash": self._hash_password(password),
            "role": role,
            "created_at": datetime.now().isoformat()
        }
        self._save_users()
        return True
    
    def change_password(self, username: str, old_password: str, new_password: str) -> bool:
        """Change user password"""
        if username not in self.users:
            return False
        
        user = self.users[username]
        if user["password_hash"] != self._hash_password(old_password):
            return False
        
        user["password_hash"] = self._hash_password(new_password)
        self._save_users()
        return True

# Global auth manager instance
auth_manager = AuthManager()
