import base64
import json
import time
from datetime import timedelta
from pathlib import Path
import httpx
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction, close_old_connections
from django.utils import timezone
from khett.models import AnalysisJob, Evidence, Control, Finding
from khett.crypto import read_evidence, cipher
from khett.services import audit

class Command(BaseCommand):
    help='Run the durable KHETT document-analysis queue'
    def add_arguments(self,parser): parser.add_argument('--once',action='store_true')
    def handle(self,*args,**options):
        while True:
            close_old_connections()
            # Interrupted jobs become visibly failed; users may retry without silent duplication.
            AnalysisJob.objects.filter(status='running',started_at__lt=timezone.now()-timedelta(minutes=20)).update(status='failed',error='Worker interrupted or analysis timeout. Submit a new analysis.',finished_at=timezone.now())
            with transaction.atomic():
                job=AnalysisJob.objects.select_for_update(skip_locked=True).filter(status='queued').order_by('created_at').first()
                if job:
                    job.status='running'; job.started_at=timezone.now(); job.save()
            if job: self.process(job)
            if options['once']: return
            time.sleep(2)
    def process(self,job):
        try:
            token=Path(settings.KHETT_SERVICE_TOKEN_FILE).read_text().strip()
            headers={'Authorization':'Bearer '+token}
            state=httpx.get(f'http://codex:8020/{job.organization_id}/status',headers=headers,timeout=40)
            if state.status_code!=200 or not state.json().get('connected'):
                raise ValueError('An organization administrator must connect Codex in Settings before AI analysis can run.')
            documents=list(Evidence.objects.filter(organization=job.organization,domain=job.domain).order_by('created_at'))
            if len(documents)>50 or sum(e.size for e in documents)>60_000_000:
                raise ValueError('Analysis limit: 50 documents and 60 MB per domain. Reduce the evidence set.')
            controls=list(Control.objects.filter(organization=job.organization,domain=job.domain))
            payload={'organization':str(job.organization_id),'domain':job.domain,'documents':[{'id':str(e.id),'filename':e.filename,'content':base64.b64encode(read_evidence(e)).decode()} for e in documents], 'controls':[{'id':str(c.id),'code':c.code,'title':c.title,'keywords':c.keywords} for c in controls]}
            response=httpx.post(settings.KHETT_ANALYZER_URL+'/analyze',json=payload,headers=headers,timeout=900)
            if response.status_code!=200:
                raise ValueError('Analysis failed. Verify Codex authentication, usage limits, document readability and source citations, then retry.')
            result=response.json()
            lookup={str(e.id):e for e in documents}; control_lookup={str(c.id):c for c in controls}
            with transaction.atomic():
                for doc in result['documents']:
                    e=lookup[doc['id']]; e.status=doc['status']; e.pages=doc.get('pages',0); e.error=doc.get('error','')
                    e.encrypted_text=cipher().encrypt(json.dumps(doc.get('chunks',[])).encode()).decode(); e.save()
                for item in result['findings']:
                    c=control_lookup[item['control_id']]
                    # Validate source scope and verbatim quotations a second time at the database boundary.
                    for citation in item['citations']:
                        e=lookup[citation['evidence_id']]
                        chunks=json.loads(cipher().decrypt(e.encrypted_text.encode()))
                        if not any(p['page']==citation['page'] and citation['quote'] in p['text'] for p in chunks):
                            raise ValueError('Unverifiable evidence citation rejected.')
                    Finding.objects.create(organization=job.organization,job=job,control=c,title=item['title'][:250],description=item['description'],recommendation=item['recommendation'],severity=item['severity'],citations=item['citations'])
                job.status='completed'; job.mode=result['mode']; job.summary=result['summary']; job.finished_at=timezone.now(); job.save()
                audit(job.organization,job.requested_by,'analysis.completed',job.id,mode=job.mode)
        except Exception as error:
            job.status='failed'; job.error=str(error)[:450] if isinstance(error,ValueError) else 'Analysis service unavailable. Check service health and retry.'; job.finished_at=timezone.now(); job.save()
            audit(job.organization,job.requested_by,'analysis.failed',job.id)
