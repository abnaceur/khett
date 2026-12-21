import hashlib
import json
from pathlib import Path
from django.core.management.base import BaseCommand
from django.db import transaction
from iam.models import User
from khett.models import Organization, Evidence, Action, Control, AnalysisJob, Finding
from khett.services import create_org
from khett.crypto import write_evidence, cipher
from khett.catalog import DOMAINS, CONTROLS

class Command(BaseCommand):
    help='Idempotent secure administrator and demo bootstrap; never prints credentials'
    def add_arguments(self,parser):
        parser.add_argument('--password-file',default='/run/secrets/admin_password')
        parser.add_argument('--demo',action='store_true')
    @transaction.atomic
    def handle(self,*args,**options):
        email='abdeljalil@42abudhabi.ae'
        user=User.objects.filter(email__iexact=email).first()
        if not user:
            password=Path(options['password_file']).read_text().strip()
            if len(password)<20: raise ValueError('Bootstrap password must have at least 20 characters')
            user=User.objects.create_superuser(email=email,password=password,first_name='Abdeljalil')
            self.stdout.write('Administrator created; password remains in the private bootstrap secret.')
        else: self.stdout.write('Administrator already exists; password unchanged.')
        # The real workspace can be renamed for its organization. A restart must
        # not create a second empty workspace merely because its name changed.
        if not Organization.objects.filter(is_demo=False).exists(): create_org('KHETT Workspace',user)
        if options['demo'] and not Organization.objects.filter(is_demo=True).exists():
            org=create_org('Al Noor Group · Demo',user,is_demo=True)
            for domain,en,ar,fr in DOMAINS:
                entries=CONTROLS[domain]
                text=f'DEMONSTRATION ONLY — {en}\nAl Noor Group sample policy, approved 2026-10-01.\nOwner: Governance Office. Review due: 2027-10-01.\n'+ '\n'.join(f'{title}: Our policy requires {keywords}. Evidence of operation must be verified by an auditor.' for code,title,keywords,framework in entries[:2])
                raw=text.encode()
                e=Evidence.objects.create(organization=org,title=en+' — sample policy',domain=domain,filename=domain+'-sample.txt',sha256=hashlib.sha256(raw).hexdigest(),size=len(raw),uploaded_by=user)
                write_evidence(e,raw)
                e.encrypted_text=cipher().encrypt(json.dumps([{'page':1,'text':text}]).encode()).decode()
                e.pages=1; e.status='ready'; e.save()
                job=AnalysisJob.objects.create(organization=org,domain=domain,status='completed',requested_by=user,mode='demo-fixture',summary='Sample assessment — not produced by AI.')
                c=Control.objects.get(organization=org,code=entries[0][0])
                Finding.objects.create(organization=org,job=job,control=c,title='Demonstration: operating evidence to verify',description='This demonstration policy states an intention. The auditor still needs dated records showing the control operated.',recommendation='Obtain an approved operating sample and record the reviewer decision.',citations=[{'evidence_id':str(e.id),'page':1,'source_id':str(e.id)+':0','quote':text.splitlines()[-2]}])
                Control.objects.filter(organization=org,code=entries[0][0]).update(status='in_progress',owner='Governance Office')
            Action.objects.create(organization=org,title='Collect dated operating evidence for the readiness review',owner='Governance Office',due_date='2026-11-15',notes='Demonstration action: attach review records, test results and approvals.')
            self.stdout.write('Demonstration organization seeded across all eight domains.')
