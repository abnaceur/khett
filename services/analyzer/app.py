"""Isolated document parser, tenant-filtered retrieval and Codex analysis."""
import base64
import hashlib
import io
import json
import math
import os
import re
import secrets
import uuid
import zipfile
from pathlib import Path
from collections import Counter
import httpx
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel, Field

app=FastAPI(title='KHETT evidence analysis',docs_url=None,redoc_url=None)
QDRANT=os.getenv('QDRANT_URL','http://qdrant:6333')
CODEX=os.getenv('CODEX_URL','http://codex:8020')
COLLECTION='khett_evidence_v1'
DIM=384

def authorize(authorization: str=Header(default='')):
    token=Path(os.getenv('SERVICE_TOKEN_FILE','/run/secrets/service_token')).read_text().strip()
    if not secrets.compare_digest(authorization,'Bearer '+token):
        raise HTTPException(401,'Service authentication required')

class Document(BaseModel):
    id: uuid.UUID
    filename: str=Field(max_length=250)
    content: str=Field(max_length=28_000_000)

class Control(BaseModel):
    id: uuid.UUID
    code: str=Field(max_length=40)
    title: str=Field(max_length=250)
    keywords: str=Field(max_length=5000)

class Analysis(BaseModel):
    organization: uuid.UUID
    domain: str=Field(max_length=40)
    documents: list[Document]=Field(max_length=50)
    controls: list[Control]=Field(max_length=100)

def extract(filename, raw):
    ext=Path(filename).suffix.lower()
    if ext in ['.docx','.xlsx']:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist())>60_000_000 or len(z.infolist())>5000:
                raise ValueError('Archive exceeds decompression limits')
    if ext=='.pdf':
        from pypdf import PdfReader
        if not raw.startswith(b'%PDF'): raise ValueError('Invalid PDF signature')
        reader=PdfReader(io.BytesIO(raw))
        if reader.is_encrypted: raise ValueError('Encrypted PDF requires an unlocked copy')
        if len(reader.pages)>250: raise ValueError('PDF exceeds 250 pages')
        pages=[(i+1,p.extract_text() or '') for i,p in enumerate(reader.pages)]
    elif ext=='.docx':
        from docx import Document as Docx
        doc=Docx(io.BytesIO(raw))
        text='\n'.join([p.text for p in doc.paragraphs]+[' | '.join(c.text for c in row.cells) for table in doc.tables for row in table.rows])
        pages=[(1,text)] # DOCX has no stable page map: page 1 denotes document text.
    elif ext=='.xlsx':
        from openpyxl import load_workbook
        book=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
        pages=[]
        for i,sheet in enumerate(book.worksheets[:30]):
            lines=[]
            for row in sheet.iter_rows(max_row=min(sheet.max_row or 0,10000),max_col=min(sheet.max_column or 0,50),values_only=True):
                lines.append(' | '.join(str(c or '') for c in row))
            pages.append((i+1,sheet.title+'\n'+'\n'.join(lines)))
        book.close()
    elif ext in ['.txt','.md','.csv']:
        pages=[(1,raw.decode('utf-8-sig'))]
    else: raise ValueError('Unsupported file format')
    if sum(len(t) for _,t in pages)>1_000_000: raise ValueError('Document exceeds one million extracted characters')
    if not any(t.strip() for _,t in pages): raise ValueError('No extractable text. Scanned documents require OCR before upload.')
    chunks=[]
    for page,text in pages:
        text=text.replace('\x00','').strip()
        for start in range(0,len(text),1200):
            fragment=text[start:start+1400].strip()
            if fragment: chunks.append({'page':page,'text':fragment})
    return chunks

def vector(text):
    values=[0.0]*DIM
    for word,count in Counter(re.findall(r'\w+',text.lower())).items():
        digest=hashlib.sha256(word.encode()).digest()
        values[int.from_bytes(digest[:4],'big')%DIM]+=count*(1 if digest[4]%2 else -1)
    norm=math.sqrt(sum(v*v for v in values)) or 1
    return [v/norm for v in values]

def tenant_filter(org,domain):
    return {'must':[{'key':'organization','match':{'value':str(org)}},{'key':'domain','match':{'value':domain}}]}

def analyze_model(organization, control, passages):
    allowed=[{'source_id':p['source_id'],'text':p['text']} for p in passages]
    token=Path(os.getenv('SERVICE_TOKEN_FILE','/run/secrets/service_token')).read_text().strip()
    response=httpx.post(f'{CODEX}/{organization}/assess',headers={'Authorization':'Bearer '+token},json={'control':control.title,'passages':allowed},timeout=260)
    if response.status_code!=200:
        raise HTTPException(502,'Codex analysis unavailable. Connect Codex and check account usage limits.')
    output=response.json()
    if not isinstance(output.get('assessment'),str) or not isinstance(output.get('recommendation'),str):
        raise HTTPException(502,'Invalid Codex assessment')
    if len(output['assessment'])>5000 or len(output['recommendation'])>5000:
        raise HTTPException(502,'Codex response exceeds output limits')
    if output.get('evidence_status') not in ['supported','partial','insufficient']:
        raise HTTPException(502,'Codex returned an invalid evidence status')
    citations=[]
    lookup={p['source_id']:p for p in passages}
    for source in output.get('sources',[]):
        if not isinstance(source,dict): raise HTTPException(502,'Invalid citation')
        p=lookup.get(source.get('source_id'))
        quote=source.get('quote','')
        if p and isinstance(quote,str) and 10<=len(quote)<=1400 and quote in p['text']:
            citations.append({'evidence_id':p['evidence_id'],'page':p['page'],'quote':quote,'source_id':p['source_id']})
        else: raise HTTPException(502,'Codex returned an unverifiable citation')
    if output['evidence_status']!='insufficient' and not citations:
        # Uncited model prose is not saved as an evidence-based assessment.
        raise HTTPException(502,'Codex did not return verifiable citations. Retry with clearer evidence.')
    return {'description':output['assessment'],'recommendation':output['recommendation'],'citations':citations,'evidence_status':output['evidence_status']}

@app.get('/health')
def health():
    return {'status':'ok','model':'codex','retrieval':'hashed-lexical-v1'}

@app.post('/analyze',dependencies=[Depends(authorize)])
def analyze(payload:Analysis):
    results=[]; chunks=[]
    total=0
    for doc in payload.documents:
        try:
            raw=base64.b64decode(doc.content,validate=True); total+=len(raw)
            if len(raw)>20_000_000 or total>60_000_000: raise ValueError('Analysis exceeds document size limits')
            extracted=extract(doc.filename,raw)
            for i,p in enumerate(extracted):
                chunks.append({**p,'source_id':f'{doc.id}:{i}','evidence_id':str(doc.id),'organization':str(payload.organization),'domain':payload.domain})
            results.append({'id':str(doc.id),'status':'ready','chunks':extracted,'pages':max(p['page'] for p in extracted)})
        except Exception:
            # Never include document bytes or parser internals in an error response.
            results.append({'id':str(doc.id),'status':'failed','error':'Document could not be extracted. Check format, size, encryption, or OCR requirements.'})
    with httpx.Client(base_url=QDRANT,timeout=30) as client:
        check=client.get(f'/collections/{COLLECTION}')
        if check.status_code==404:
            created=client.put(f'/collections/{COLLECTION}',json={'vectors':{'size':DIM,'distance':'Cosine'}})
            if created.status_code not in [200,409]: created.raise_for_status()
        elif check.status_code!=200: check.raise_for_status()
        # Replace this organization's domain snapshot. Never search another tenant's vectors.
        deleted=client.post(f'/collections/{COLLECTION}/points/delete?wait=true',json={'filter':tenant_filter(payload.organization,payload.domain)})
        deleted.raise_for_status()
        for offset in range(0,len(chunks),100):
            points=[{'id':str(uuid.uuid5(uuid.NAMESPACE_URL,p['organization']+':'+p['source_id'])),'vector':vector(p['text']),'payload':p} for p in chunks[offset:offset+100]]
            r=client.put(f'/collections/{COLLECTION}/points?wait=true',json={'points':points}); r.raise_for_status()
        findings=[]; model_count=0
        for control in payload.controls:
            r=client.post(f'/collections/{COLLECTION}/points/query',json={'query':vector(control.title+' '+control.keywords),'filter':tenant_filter(payload.organization,payload.domain),'limit':3,'with_payload':True,'score_threshold':0.12})
            r.raise_for_status()
            passages=[p['payload'] for p in r.json()['result']['points']]
            if not passages and chunks:
                # Give multilingual documents a review opportunity when English lexical matching misses them.
                seen=set()
                for chunk in chunks:
                    if chunk['evidence_id'] not in seen:
                        passages.append(chunk);seen.add(chunk['evidence_id'])
                    if len(passages)==3:break
            output=analyze_model(payload.organization,control,passages) if passages else None
            if output: model_count+=1
            else:
                output={'description':'Related passages were retrieved. A reviewer must verify scope, approval, operating effectiveness and recency.' if passages else 'No sufficiently related evidence was found in the submitted documents. This is an evidence gap, not proof that the control is absent.', 'recommendation':f'Obtain dated, approved evidence for “{control.title}”, identify the control owner, and test a sample of operation.', 'citations':[{'evidence_id':p['evidence_id'],'page':p['page'],'source_id':p['source_id'],'quote':p['text'][:600]} for p in passages]}
            findings.append({'control_id':str(control.id),'title':('Evidence review: ' if passages and output.get('evidence_status')!='insufficient' else 'Evidence gap: ')+control.title,'severity':'medium','mode':'codex' if passages else 'evidence-gap','has_evidence':bool(passages),**output})
    return {'documents':results,'findings':findings,'mode':'codex' if model_count else 'evidence-gap-check','summary':f'{len(results)} documents processed; {len(findings)} draft assessments; {model_count} model-assisted assessments. Human review required. Only selected evidence passages were assessed; review the complete source documents before making a decision.'}
