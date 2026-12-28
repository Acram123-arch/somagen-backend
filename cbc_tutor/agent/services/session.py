from typing import Optional, Any
import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1 import ArrayUnion
from google.adk.sessions import BaseSessionService, Session
from google.adk.sessions.base_session_service import ListSessionsResponse
from google.adk.events import Event
from google.genai.types import Content, Part
import asyncio
import uuid
import datetime
import os
import json
from google.adk.sessions.base_session_service import GetSessionConfig
from typing_extensions import override


firebase_cred_json = os.environ.get("FIREBASE_CREDENTIALS")
#cred = credentials.Certificate(cert="C:/Users/ACRAM KAGIMU/Desktop/test_build/cbc_tutor/agent/services/cbctutor.json")
if firebase_cred_json:
    cred_dict = json.loads(firebase_cred_json)
    cred = credentials.Certificate(cred_dict)
else:
    #cred = credentials.Certificate(cert="C:/tutor/somagen.json")
    raise ValueError("FIREBASE_CREDENTIALS environment variable not set")


firebase_admin.initialize_app(cred)

# Firestore client
db = firestore.client()

# Tool calls/responses whose names start with this prefix are used once
# (in memory, during the turn) and are never written to Firestore.
EPHEMERAL_TOOL_PREFIX = ("instructions_for_question_generation", "show_generate_item_tool", "instructions_for_solution_generation")


def _is_ephemeral(part) -> bool:
    fc, fr = part.function_call, part.function_response
    name = (fc.name if fc else None) or (fr.name if fr else None)
    return bool(name and name.startswith(EPHEMERAL_TOOL_PREFIX))


class FirebaseServiceSession(BaseSessionService):
    def __init__(self):
        super().__init__()
        self.collection_ref = db.collection("cbc_tutor_sessions")
        self.user_state_ref = db.collection("cbc_tutor_user_state")
        self.app_state_ref = db.collection("cbc_tutor_app_state")


    # --------------------------------------------
    # CREATE SESSION
    # --------------------------------------------

    @override
    async def create_session(
            self,
            *,
            app_name: str,
            user_id: str,
            state: Optional[dict[str, Any]] = None,
            session_id: Optional[str] = None,
    ) -> Session:
        session_id = str(uuid.uuid4())  # <- creates a new session in firestore.
        doc_ref = self.collection_ref.document(session_id)

        # Extract and separate states
        state_deltas = self._extract_state_delta(state)
        app_state_delta = state_deltas["app"]
        user_state_delta = state_deltas["user"]
        session_state = state_deltas["session"]

        # ___handle app state
        app_doc_ref = self.app_state_ref.document(app_name)  # FIX: was the literal "app_name"
        app_doc = await asyncio.to_thread(app_doc_ref.get)
        current_app_state = app_doc.to_dict().get("state", {}) if app_doc.exists else {}

        # Merge new app state delta
        new_app_state = current_app_state | app_state_delta
        app_data = {"app_name": app_name, "state": new_app_state}
        await asyncio.to_thread(app_doc_ref.set, app_data, True, None, None)  # merge=True handles existing document

        # ___handle user state
        #
        user_state_id = f"{app_name}:{user_id}"
        user_doc_ref = self.user_state_ref.document(user_state_id)
        user_doc = await asyncio.to_thread(user_doc_ref.get)
        current_user_state = user_doc.to_dict().get("state", {}) if user_doc.exists else {}

        # Merge new user state delta
        new_user_state = current_user_state | user_state_delta
        user_data = {"app_name": app_name, "user_id": user_id, "state": new_user_state}
        await asyncio.to_thread(user_doc_ref.set, user_data, True, None, None)

        # ---Handle session state

        session_data = {
            "app_name": app_name,
            "user_id": user_id,
            "state": session_state,
            "events": [],  # stores a list of event dictionaries,
            "last_updated": datetime.datetime.now(datetime.UTC)
        }
        await asyncio.to_thread(doc_ref.set, session_data, False, None, None)

        # Merge all states for response (prefixes restored)
        merged_state = self._merge_state(new_app_state, new_user_state, session_state)
        return Session(
            app_name=app_name,
            user_id=user_id,
            state=merged_state,
            id=doc_ref.id,
            events=[]
        )

    # ---------------------------------------
    # GET SESSION
    # ---------------------------------------

    @override
    async def get_session(
            self,
            *,
            app_name: str,
            user_id: str,
            session_id: str,
            config: Optional[GetSessionConfig] = None,
    ) -> Optional[Session]:

        # Fetch all required documents concurrently

        session_doc_ref = self.collection_ref.document(session_id)
        app_doc_ref = self.app_state_ref.document(app_name)
        user_state_id = f'{app_name}:{user_id}'
        user_doc_ref = self.user_state_ref.document(user_state_id)

        # Create List of synchronous Firestore read operations
        tasks = [
            asyncio.to_thread(session_doc_ref.get),
            asyncio.to_thread(app_doc_ref.get),
            asyncio.to_thread(user_doc_ref.get)
        ]
        # Execute all reads concurrently
        session_doc, app_doc, user_doc = await asyncio.gather(*tasks)

        #doc = await asyncio.to_thread(session_doc_ref.get)
        if not session_doc.exists:
            return None
        session_data = session_doc.to_dict()
        events = session_data['events']
        # EXTRACT AND MERGE STATES

        session_state = session_data.get("state", {})  # <- session_state
        app_state = app_doc.to_dict().get("state", {}) if app_doc.exists else {}  # <- app state
        user_state = user_doc.to_dict().get("state", {}) if user_doc.exists else {}  # <- user state

        # Merge the three states (prefixes restored)
        merged_state = self._merge_state(app_state, user_state, session_state)

        filtered_events_data = session_data.get("events", [])
        if config and config.after_timestamp:
            after_dt = datetime.datetime.fromtimestamp(config.after_timestamp, tz=datetime.UTC)
            pass
        if config and config.num_recent_events:
            # Get last N events. Since events are appended, the end of the list is the most recent.
            filtered_events_data = filtered_events_data[-config.num_recent_events:]
            # convert storage events to ADK events object
            events = [self._storage_to_event(e) for e in filtered_events_data]

        '''for e in session_data.get("events", []):
            content_struct = e["content"]
            events.append(
                Event(
                    invocation_id=e["invocation_id"],
                    author=e["author"],
                    content=Content(
                        role=content_struct["role"],
                        parts=[Part(text=p["text"]) for p in content_struct.get("parts", [])]
                    )
                )
            )'''

        return Session(
            app_name=session_data["app_name"],
            user_id=session_data["user_id"],
            id=session_doc_ref.id,
            state=merged_state,  #data.get('state',{"app":{},"user":{}, "session":{}}),
            events=events,
        )
    # ----------------------------------------------
    # APPEND EVENT
    # ----------------------------------------------
    @override
    async def append_event(self, session: Session, event: Event) -> Event:
        #doc_ref = self.collection_ref.document(session.id)

        # Trim temp state before persisting
        event = self._trim_temp_delta_state(event)

        # Fetch all required documents concurrently

        session_doc_ref = self.collection_ref.document(session.id)
        app_doc_ref = self.app_state_ref.document(session.app_name)
        user_state_id = f'{session.app_name}:{session.user_id}'
        user_doc_ref = self.user_state_ref.document(user_state_id)

        # Create List of synchronous Firestore read operations
        tasks = [
            asyncio.to_thread(session_doc_ref.get),
            asyncio.to_thread(app_doc_ref.get),
            asyncio.to_thread(user_doc_ref.get)
        ]
        # Execute all reads concurrently
        session_doc, app_doc, user_doc = await asyncio.gather(*tasks)
        if not session_doc.exists:
            raise ValueError(f"Session: {session.id} not found")
        storage_session_data = session_doc.to_dict()
        storage_app_data = app_doc.to_dict() if app_doc.exists else {}
        storage_user_data = user_doc.to_dict() if user_doc.exists else {}

        # Staleness check -- Comparing stored timestamp with in-memory session object
        storage_last_updated: datetime = storage_session_data.get("last_updated")
        if storage_last_updated and session.last_update_time:
            storage_ts = storage_last_updated.timestamp()
            if storage_ts > session.last_update_time:
                raise ValueError(
                    "The last_update_time provided in the session object"
                    f"{datetime.date.fromtimestamp(session.last_update_time)} is"
                    "earlier than the update_time in the storage_session. "
                    "Please check if it is a stale session"
                )

        # Extract and Merge State

        app_state_delta = {}
        user_state_delta = {}
        session_state_delta = {}

        if event.actions and event.actions.state_delta:
            state_deltas = self._extract_state_delta(event.actions.state_delta)
            app_state_delta = state_deltas["app"]
            user_state_delta = state_deltas["user"]
            session_state_delta = state_deltas["session"]

        # Apply state deltas to the storage data
        new_app_state = storage_app_data.get("state", {}) | app_state_delta
        new_user_state = storage_user_data.get("state", {}) | user_state_delta
        new_session_state = storage_session_data.get("state", {}) | session_state_delta

        # Build only the parts that should be persisted
        parts_data = []
        parts = event.content.parts if event.content and event.content.parts else []
        for p in parts:
            if _is_ephemeral(p):
                continue  # used once, never stored
            if p.text:
                parts_data.append({"text": p.text})
            elif p.function_call:
                parts_data.append({"function_call": p.function_call.to_json_dict()})
            elif p.function_response:
                parts_data.append({"function_response": p.function_response.to_json_dict()})

        current_time = datetime.datetime.now(datetime.UTC)

        # Firestore update operations are Done individually
        # Update App State
        if app_state_delta:
            await asyncio.to_thread(app_doc_ref.set, {"state": new_app_state}, True, None, None)
        # Update User State
        if user_state_delta:
            await asyncio.to_thread(user_doc_ref.set, {"state": new_user_state}, True, None, None)

        # Update Session doc only if there is something to store
        if parts_data or session_state_delta:
            session_update_data = {
                "state": new_session_state,
                "last_updated": current_time
            }
            if parts_data:
                session_update_data["events"] = ArrayUnion([{
                    "invocation_id": event.invocation_id,
                    "author": event.author,
                    "content": {
                        "role": event.content.role,
                        "parts": parts_data
                    }
                }])
            await asyncio.to_thread(session_doc_ref.update, session_update_data, None, None, None)
            # Update the local timestamp for the next Staleness check
            session.last_update_time = current_time.timestamp()

        # ALWAYS keep the full event in memory so the model sees it this turn
        session.events.append(event)
        # Update the state on the in-memory object (prefixes restored)
        merged_state = self._merge_state(new_app_state, new_user_state, new_session_state)
        session.state = merged_state

        return event
    # ----------------------------------------------
    # LIST SESSIONS
    # ----------------------------------------------

    @override
    async def list_sessions(
            self, *, app_name: str, user_id: Optional[str] = None
    ) -> ListSessionsResponse:
        doc_ref = self.collection_ref.where("user_id", "==", user_id)
        docs = await asyncio.to_thread(doc_ref.stream)
        sessions = []
        for doc in docs:
            data = doc.to_dict()
            sessions.append(
                Session(
                    app_name=data["app_name"],
                    id=doc.id,
                    user_id=data["user_id"],
                    state=data.get("state", {"app": {}, "user": {}, "session": {}}),
                    events=data.get("events", [])
                )
            )
        return ListSessionsResponse(sessions=sessions)

    # --------------------------------------------------
    # DELETE SESSION
    # --------------------------------------------------

    @override
    async def delete_session(
            self, *, app_name: str, user_id: str, session_id: str
    ) -> None:
        doc_ref = self.collection_ref.document(session_id)
        await asyncio.to_thread(doc_ref.delete)

    @staticmethod
    def _merge_state(app: dict, user: dict, session: dict) -> dict:
        """Combine the three state scopes, restoring the app:/user: prefixes
        that _extract_state_delta strips before storage."""
        return (
            {f"app:{k}": v for k, v in app.items()}
            | {f"user:{k}": v for k, v in user.items()}
            | session
        )

    @staticmethod
    def _extract_state_delta(state: Optional[dict[str, Any]]) -> dict[str, dict] | None:
        """Splits a state dictionary into app, user, and session deltas."""
        if not state:
            return {"app": {}, "user": {}, "session": {}}
        app_delta = {}
        user_delta = {}
        session_delta = {}
        for key, value in state.items():
            if key.startswith("app:"):
                # store without prefix
                app_delta[key[4:]] = value
            elif key.startswith("user:"):
                user_delta[key[5:]] = value
            else:
                # keys with no prefix (or any other prefix) are session-scoped
                session_delta[key] = value
        return {"app": app_delta, "user": user_delta, "session": session_delta}

    @staticmethod
    def _storage_to_event(e: dict[str, Any]) -> Event:
        content_struct = e["content"]
        return Event(
            invocation_id=e["invocation_id"],
            author=e["author"],
            content=Content(
                role=content_struct["role"],
                parts=[Part(text=p["text"]) for p in content_struct.get("parts", [])]
            )
        )
