import importlib.util
import asyncio
from pathlib import Path
from fastapi.testclient import TestClient
import pytest
spec=importlib.util.spec_from_file_location('codex_bridge',Path(__file__).parents[1]/'services/codex/app.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
ORG='00000000-0000-0000-0000-000000000001'

@pytest.fixture
def bridge(monkeypatch,tmp_path):
    token=tmp_path/'token';token.write_text('service-secret')
    monkeypatch.setenv('SERVICE_TOKEN_FILE',str(token));monkeypatch.setattr(c,'ROOT',tmp_path/'state');c.clients.clear()
    return TestClient(c.app)

def test_auth_required_for_connection_and_execution(bridge):
    assert bridge.get(f'/{ORG}/status').status_code==401
    assert bridge.post(f'/{ORG}/login').status_code==401
    assert bridge.post(f'/{ORG}/logout').status_code==401
    assert bridge.post(f'/{ORG}/assess',json={'control':'x','passages':[]}).status_code==401

def test_no_arbitrary_tenant_paths(bridge):
    assert bridge.get('/not-a-uuid/status',headers={'Authorization':'Bearer service-secret'}).status_code==422

def test_connection_only_returns_safe_account_fields(bridge,monkeypatch):
    async def rpc(self,method,params=None,start=True):return {'account':{'type':'chatgpt','email':'admin@test.invalid','planType':'business','accessToken':'SHOULD-NOT-LEAK'}}
    monkeypatch.setattr(c.Client,'call',rpc)
    r=bridge.get(f'/{ORG}/status',headers={'Authorization':'Bearer service-secret'})
    assert r.status_code==200 and r.json()['connected']
    assert 'SHOULD-NOT-LEAK' not in r.text

def test_device_login_link_and_code_and_cancel(bridge,monkeypatch):
    events=[]
    async def rpc(self,method,params=None,start=True):
        events.append(method)
        if method=='account/read':return {'account':None}
        if method=='account/login/start':return {'loginId':'id','verificationUrl':'https://auth.openai.com/codex/device','userCode':'TEST-ONLY'}
        return {}
    monkeypatch.setattr(c.Client,'call',rpc)
    headers={'Authorization':'Bearer service-secret'}
    r=bridge.post(f'/{ORG}/login',headers=headers)
    assert r.json()['login']['userCode']=='TEST-ONLY'
    r=bridge.post(f'/{ORG}/logout',headers=headers)
    assert r.json()['login'] is None
    assert 'account/login/cancel' in events and 'account/logout' in events

def test_device_login_rejects_untrusted_url(bridge,monkeypatch):
    async def rpc(self,method,params=None,start=True):
        if method=='account/read':return {'account':None}
        if method=='account/login/start':return {'loginId':'id','verificationUrl':'https://evil.example/login','userCode':'TEST'}
        return {}
    monkeypatch.setattr(c.Client,'call',rpc)
    assert bridge.post(f'/{ORG}/login',headers={'Authorization':'Bearer service-secret'}).status_code==502

def test_signed_out_analysis_is_explicitly_blocked(bridge,monkeypatch):
    async def rpc(self,method,params=None,start=True):return {'account':None}
    monkeypatch.setattr(c.Client,'call',rpc)
    r=bridge.post(f'/{ORG}/assess',headers={'Authorization':'Bearer service-secret'},json={'control':'Access review','passages':[]})
    assert r.status_code==409

def test_process_environment_omits_host_credentials():
    env=c.environment('/private/org-a')
    assert env['CODEX_HOME']=='/private/org-a'
    assert 'OPENAI_API_KEY' not in env and 'AWS_SECRET_ACCESS_KEY' not in env
