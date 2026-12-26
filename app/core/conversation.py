"""有界对话历史，按完整问答轮次保存。"""

from collections import OrderedDict, deque
from threading import Lock

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from app.config import HISTORY_TURNS


class ConversationManager:
    def __init__(self, max_history: int = HISTORY_TURNS, capacity: int = 128):
        self.max_history = max_history
        self.capacity = capacity
        self._sessions: OrderedDict[str, deque] = OrderedDict()
        self._lock = Lock()

    def get_history(self, session_id: str) -> list[BaseMessage]:
        with self._lock:
            pairs = list(self._sessions.get(session_id, ()))
        history = []
        for question, answer in pairs:
            history.extend([HumanMessage(content=question), AIMessage(content=answer)])
        return history

    def add_turn(self, session_id: str, question: str, answer: str) -> None:
        with self._lock:
            if session_id not in self._sessions:
                if len(self._sessions) >= self.capacity:
                    self._sessions.popitem(last=False)
                self._sessions[session_id] = deque(maxlen=self.max_history)
            self._sessions[session_id].append((question, answer))
            self._sessions.move_to_end(session_id)

    def reset(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)
