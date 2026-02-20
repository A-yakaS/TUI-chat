import json
import os
import uuid
from datetime import datetime
from typing import List, Dict, Optional

class HistoryManager:
    def __init__(self, storage_path: str = None):
        if storage_path:
            self.storage_path = storage_path
        else:
            self.storage_path = os.path.expanduser("~/.tui_chat/history.json")
        
        self.ensure_storage_exists()

    def ensure_storage_exists(self):
        directory = os.path.dirname(self.storage_path)
        if not os.path.exists(directory):
            os.makedirs(directory)
        
        if not os.path.exists(self.storage_path):
            with open(self.storage_path, 'w') as f:
                json.dump({}, f)

    def load_all_sessions(self) -> Dict:
        try:
            with open(self.storage_path, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return {}

    def save_all_sessions(self, sessions: Dict):
        with open(self.storage_path, 'w') as f:
            json.dump(sessions, f, indent=4)

    def create_new_session(self, title: str = "New Chat", model: str = "minimax") -> str:
        sessions = self.load_all_sessions()
        session_id = str(uuid.uuid4())
        sessions[session_id] = {
            "id": session_id,
            "title": title,
            "model": model,
            "created_at": datetime.now().isoformat(),
            "messages": []
        }
        self.save_all_sessions(sessions)
        return session_id

    def get_session(self, session_id: str) -> Optional[Dict]:
        sessions = self.load_all_sessions()
        return sessions.get(session_id)

    def add_message(self, session_id: str, role: str, content: str):
        sessions = self.load_all_sessions()
        if session_id in sessions:
            sessions[session_id]["messages"].append({
                "role": role,
                "content": content,
                "timestamp": datetime.now().isoformat()
            })
            # Update title based on first user message if it's the default title
            if sessions[session_id]["title"] == "New Chat" and role == "user":
                sessions[session_id]["title"] = content[:30] + "..." if len(content) > 30 else content
            
            self.save_all_sessions(sessions)

    def delete_session(self, session_id: str):
        sessions = self.load_all_sessions()
        if session_id in sessions:
            del sessions[session_id]
            self.save_all_sessions(sessions)

    def list_sessions(self) -> List[Dict]:
        sessions = self.load_all_sessions()
        # Return list sorted by creation time desc
        return sorted(sessions.values(), key=lambda x: x["created_at"], reverse=True)
