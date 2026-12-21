import importlib.util
import io
import math
from pathlib import Path
import pytest
spec=importlib.util.spec_from_file_location('analyzer',Path(__file__).parents[1]/'services/analyzer/app.py')
a=importlib.util.module_from_spec(spec); spec.loader.exec_module(a)

def test_extract_unicode_and_page_anchors():
    chunks=a.extract('policy.txt','حوكمة البيانات\nPolitique de sécurité'.encode())
    assert chunks[0]['page']==1
    assert 'حوكمة' in chunks[0]['text']

def test_scanned_empty_document_is_not_evidence():
    with pytest.raises(ValueError): a.extract('empty.txt',b'   ')

def test_binary_and_invalid_pdf_rejected():
    with pytest.raises(ValueError): a.extract('malware.exe',b'executable')
    with pytest.raises(ValueError): a.extract('fake.pdf',b'not pdf')

def test_tenant_filter_always_scopes_both_dimensions():
    f=a.tenant_filter('tenant-a','iam')
    assert f=={'must':[{'key':'organization','match':{'value':'tenant-a'}},{'key':'domain','match':{'value':'iam'}}]}

def test_vectors_are_deterministic_and_normalized():
    v=a.vector('Identity access review')
    assert len(v)==384 and v==a.vector('Identity access review')
    assert sum(x*x for x in v)==pytest.approx(1)

def test_docx_tables_are_extracted():
    from docx import Document
    doc=Document(); doc.add_paragraph('Review evidence'); t=doc.add_table(rows=1,cols=2); t.cell(0,0).text='Owner'; t.cell(0,1).text='Governance'
    stream=io.BytesIO();doc.save(stream)
    assert 'Owner | Governance' in a.extract('record.docx',stream.getvalue())[0]['text']

def test_spreadsheet_extraction():
    from openpyxl import Workbook
    b=Workbook();b.active.append(['Asset','Owner']);b.active.append(['Router','IT']);s=io.BytesIO();b.save(s)
    assert 'Router | IT' in a.extract('assets.xlsx',s.getvalue())[0]['text']

def test_model_citation_must_exist(monkeypatch,tmp_path):
    secret=tmp_path/'token';secret.write_text('test-service-token');monkeypatch.setenv('SERVICE_TOKEN_FILE',str(secret))
    class Result:
        status_code=200
        def json(self):return {'assessment':'Claim','recommendation':'Review','sources':[{'source_id':'invented','quote':'invented quote'}]}
    monkeypatch.setattr(a.httpx,'post',lambda *args,**kwargs:Result())
    c=a.Control(id='00000000-0000-0000-0000-000000000001',code='IAM',title='Access',keywords='access')
    with pytest.raises(a.HTTPException): a.analyze_model('org',c,[{'source_id':'real','evidence_id':'e','page':1,'text':'Access is reviewed annually.'}])

def test_insufficient_evidence_may_have_no_citations(monkeypatch,tmp_path):
    secret=tmp_path/'token';secret.write_text('test-service-token');monkeypatch.setenv('SERVICE_TOKEN_FILE',str(secret))
    class Result:
        status_code=200
        def json(self):return {'evidence_status':'insufficient','assessment':'The passage does not establish the control.','recommendation':'Obtain operating evidence.','sources':[]}
    monkeypatch.setattr(a.httpx,'post',lambda *args,**kwargs:Result())
    c=a.Control(id='00000000-0000-0000-0000-000000000001',code='IAM',title='Access',keywords='access')
    result=a.analyze_model('org',c,[{'source_id':'real','evidence_id':'e','page':1,'text':'Unrelated policy text.'}])
    assert result['evidence_status']=='insufficient' and result['citations']==[]

def test_valid_verbatim_citation_keeps_evidence_identity(monkeypatch,tmp_path):
    secret=tmp_path/'token';secret.write_text('test-service-token');monkeypatch.setenv('SERVICE_TOKEN_FILE',str(secret))
    class Result:
        status_code=200
        def json(self):return {'evidence_status':'partial','assessment':'Annual access review is described.','recommendation':'Obtain a signed review.','sources':[{'source_id':'real','quote':'Access is reviewed annually.'}]}
    monkeypatch.setattr(a.httpx,'post',lambda *args,**kwargs:Result())
    c=a.Control(id='00000000-0000-0000-0000-000000000001',code='IAM',title='Access',keywords='access')
    result=a.analyze_model('org',c,[{'source_id':'real','evidence_id':'e','page':3,'text':'Access is reviewed annually.'}])
    assert result['citations'][0]['evidence_id']=='e' and result['citations'][0]['page']==3

def test_real_qdrant_isolates_organizations(monkeypatch):
    import os,uuid,base64
    if not os.getenv('KHETT_QDRANT_TEST'):pytest.skip('Set KHETT_QDRANT_TEST=1 inside the Compose network')
    organizations=[uuid.uuid4(),uuid.uuid4()]
    def model(org,control,passages):
        return {'description':'Fixture assessment','recommendation':'Review','evidence_status':'partial','citations':[{'evidence_id':p['evidence_id'],'page':p['page'],'source_id':p['source_id'],'quote':p['text']} for p in passages]}
    monkeypatch.setattr(a,'analyze_model',model)
    ids=[]
    try:
        for org,secret in zip(organizations,['A-UNIQUE-RECORD','B-CONFIDENTIAL-RECORD']):
            eid=uuid.uuid4();ids.append(str(eid))
            payload=a.Analysis(organization=org,domain='iam',documents=[a.Document(id=eid,filename='access.txt',content=base64.b64encode(('Privileged access review quarterly '+secret).encode()).decode())],controls=[a.Control(id=uuid.uuid4(),code='IAM-02',title='Privileged access review',keywords='access review quarterly')])
            result=a.analyze(payload)
            assert all(c['evidence_id']==str(eid) for f in result['findings'] for c in f['citations'])
        r=a.httpx.post(a.QDRANT+f'/collections/{a.COLLECTION}/points/query',json={'query':a.vector('access review'),'filter':a.tenant_filter(organizations[0],'iam'),'limit':100,'with_payload':True})
        assert r.status_code==200
        assert all(p['payload']['evidence_id']==ids[0] for p in r.json()['result']['points'])
    finally:
        for org in organizations:a.httpx.post(a.QDRANT+f'/collections/{a.COLLECTION}/points/delete?wait=true',json={'filter':a.tenant_filter(org,'iam')})
