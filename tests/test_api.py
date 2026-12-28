from fastapi.testclient import TestClient
from unittest.mock import MagicMock, AsyncMock
from cbc_tutor.api.main import APP_NAME
from google.cloud import firestore



class TestDeleteSession:
    url = '/delete_session/s1'

    def test_delete_session(self,client:TestClient,doc_ref:MagicMock,firebase_session:AsyncMock):
        r = client.delete(self.url)
        assert r.status_code == 200
        firebase_session.delete_session.assert_awaited_once_with(user_id='user-1',app_name=APP_NAME,session_id='s1')
        doc_ref.delete.assert_called_once()


    def test_delete_session_fail(self,client:TestClient,firebase_session:AsyncMock):
        firebase_session.delete_session.side_effect = RuntimeError('session_down')
        r = client.delete(self.url)
        assert r.status_code == 500

    def test_other_user_forbidden(self,client:TestClient,doc_ref:MagicMock):
        doc_ref.get.return_value.to_dict.return_value = {'uid':'user-2'} 
        r = client.delete(self.url)
        assert r.status_code == 403
        doc_ref.delete.assert_not_called()

    def test_session_not_exist(self,client:TestClient,doc_ref:MagicMock):
        doc_ref.get.return_value.exists = False 
        r= client.delete(self.url)
        assert r.status_code == 200
        doc_ref.delete.assert_not_called()

class TestQuery:
    url = '/query/'

    def test_query_success(self,client:TestClient):
        r = client.post(self.url,json={'message':'hi','session_id':'s1'})
        assert r.status_code == 200
        assert r.json() == {'answer':'Hello','session_id':'s1'}

    def test_empty_message_fail(self, client:TestClient,runner:MagicMock):
            r = client.post(self.url, json={'message':'','session_id':'s1'})
            assert r.status_code == 400
            assert r.json() == {'detail':'Message cannot be empty'}
            runner.assert_not_called()

    def test_paywall_check(self, client:TestClient,user_ref:MagicMock, runner:MagicMock):
        user_ref.get.return_value.to_dict.return_value = {'subscription_status':'INACTIVE',
                                                          'free_messages_used':3}
        r = client.post(self.url,json={'message':'hi','session_id':'s1'})
        assert r.status_code == 402
        assert r.json() == {'detail':'Payment required'}
        runner.run_async.assert_not_called()

    def test_subscription_exhausted(self, client:TestClient,user_ref:MagicMock, runner:MagicMock):
        user_ref.get.return_value.to_dict.return_value = {'subscription_status':'ACTIVE',
                                                          'sub_message_limit':20,
                                                          'sub_messages_used':20}
        r = client.post(self.url,json={'message':'hi','session_id':'s1'})
        assert r.status_code == 402
        assert r.json() == {'detail':'Message limit reached for your plan.'}
        runner.run_async.assert_not_called()

    def test_free_message_increment(self,client:TestClient,user_ref:MagicMock, runner:MagicMock):
        user_ref.get.return_value.to_dict.return_value = {'subscription_status':'INACTIVE','free_messages_used':0}
        r = client.post(self.url,json={'message':'hi','session_id':'s1'})
        assert r.status_code == 200
        user_ref.update.assert_called_once_with({"free_messages_used":firestore.Increment(1)})
    
    
        