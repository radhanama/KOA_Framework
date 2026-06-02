from collections.abc import MutableMapping

from koa.features.user_information_needs.schemas import SessionRecord


class InMemoryUserInformationNeedsStorage:
    def __init__(self) -> None:
        self._sessions: MutableMapping[str, SessionRecord] = {}

    def save(self, session: SessionRecord) -> SessionRecord:
        self._sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> SessionRecord | None:
        return self._sessions.get(session_id)
