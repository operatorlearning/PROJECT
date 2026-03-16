from typing import List, Optional
from collections import deque
from app.core.llm.client import ChatMessage


class ConversationMemory:
    """对话记忆管理"""

    def __init__(self, max_messages: int = 20):
        self.max_messages = max_messages
        self._messages: deque[ChatMessage] = deque(maxlen=max_messages)

    def add_user_message(self, content: str):
        self._messages.append(ChatMessage(role="user", content=content))

    def add_assistant_message(self, content: str):
        self._messages.append(ChatMessage(role="assistant", content=content))

    def get_history(self) -> List[ChatMessage]:
        return list(self._messages)

    def clear(self):
        self._messages.clear()

    def __len__(self) -> int:
        return len(self._messages)
