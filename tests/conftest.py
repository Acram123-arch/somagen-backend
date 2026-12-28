from dotenv import load_dotenv
load_dotenv(".env", override=True)

import pytest
from pytest import MonkeyPatch
from cbc_tutor.api import main
from unittest.mock import MagicMock,AsyncMock
from cbc_tutor.api.main import app, get_app_contexts,get_current_user,APP_NAME
from fastapi.testclient import TestClient
from types import SimpleNamespace


@pytest.fixture()
def doc_ref(monkeypatch:MonkeyPatch):
    """Fetches mock firebase document reference"""
    db = MagicMock()
    monkeypatch.setattr(target=main, name='db',value=db)
    ref = db.collection.return_value.document.return_value
    ref.get.return_value.exists = True
    ref.get.return_value.to_dict.return_value = {'uid':'user-1'}
    return ref

@pytest.fixture()
def user_ref(monkeypatch:MonkeyPatch):
    db = MagicMock()
    monkeypatch.setattr(main,'db',db)
    ref = db.collection.return_value.document.return_value
    ref.get.return_value.exists = True
    ref.get.return_value.to_dict.return_value = {'uid':'user-1','subscription_status':'INACTIVE','free_messages_used':0,'sub_message_limit':20,'sub_messages_used':0}
    return ref


@pytest.fixture()
def firebase_session():
    service = AsyncMock()
    service.get_session.return_value.id = 's1'
    return service

@pytest.fixture()
def runner()->MagicMock:
    """Running Agent"""
    async def events(**kwgs):
        ev = MagicMock()
        ev.usage_metadata = None
        ev.get_function_responses.return_value = []
        ev.is_final_response.return_value = True
        ev.content.parts = [SimpleNamespace(text='Hello')]
        yield ev
    mock_runner = MagicMock()
    mock_runner.run_async.side_effect = events
    return mock_runner


@pytest.fixture()
def client(firebase_session,doc_ref, runner,user_ref):
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(uid="user-1")
    app.dependency_overrides[get_app_contexts] = lambda: SimpleNamespace(session_service=firebase_session, runner=runner)
    yield TestClient(app)
    app.dependency_overrides.clear()

