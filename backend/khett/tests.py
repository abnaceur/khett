import io
import secrets
import tempfile
from pathlib import Path
from unittest.mock import patch
from cryptography.fernet import Fernet
from django.test import TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient
from iam.models import User, RoleAssignment
from .models import Control, Evidence, Finding, AnalysisJob, Action, AuditEvent
from .services import create_org, add_member
from .catalog import DOMAINS, REPORTS
from .reports import render_report
from .crypto import read_evidence

class WorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin=User.objects.create_superuser(email='root@khett.test',password=secrets.token_urlsafe(32))
        cls.analyst=User.objects.create_user(email='analyst@khett.test',password=secrets.token_urlsafe(32))
        cls.viewer=User.objects.create_user(email='viewer@khett.test',password=secrets.token_urlsafe(32))
        cls.auditor=User.objects.create_user(email='auditor@khett.test',password=secrets.token_urlsafe(32))
        cls.a=create_org('Organization A',cls.admin)
        cls.b=create_org('Organization B',cls.admin)
        for user,role in [(cls.analyst,'analyst'),(cls.viewer,'viewer'),(cls.auditor,'auditor')]: add_member(cls.a,user,role)
    def setUp(self):
        self.client=APIClient();self.client.force_authenticate(self.analyst)
        self.temp=tempfile.TemporaryDirectory(); key=Path(self.temp.name)/'key';key.write_bytes(Fernet.generate_key())
        self.settings=override_settings(KHETT_EVIDENCE_KEY_FILE=str(key),KHETT_STORAGE=self.temp.name)
        self.settings.enable();self.addCleanup(self.settings.disable);self.addCleanup(self.temp.cleanup)
    def url(self,kind,org=None): return f'/api/khett/{(org or self.a).id}/{kind}/'
    def test_unauthenticated_requests_denied(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/khett/organizations/').status_code,401)
    def test_bootstrap_preserves_a_renamed_real_workspace(self):
        from django.core.management import call_command
        from .models import Organization
        User.objects.create_superuser(email='abdeljalil@42abudhabi.ae',password=secrets.token_urlsafe(32))
        self.a.name='42 Abu Dhabi';self.a.save()
        before=set(Organization.objects.values_list('id',flat=True))
        call_command('khett_bootstrap',stdout=io.StringIO())
        self.assertEqual(set(Organization.objects.values_list('id',flat=True)),before)
        self.a.refresh_from_db();self.assertEqual(self.a.name,'42 Abu Dhabi')
    def test_native_evidence_writes_resolve_model_permissions_and_reject_foreign_scope(self):
        from core.models import Evidence as CoreEvidence
        response=self.client.post('/api/evidences/',{'name':'Source record','folder':str(self.a.folder_id),'link':'https://localhost:8443/workspace'},format='json')
        self.assertEqual(response.status_code,201,response.data)
        evidence=CoreEvidence.objects.get(pk=response.data['id'])
        response=self.client.patch(f'/api/evidences/{evidence.id}/',{'description':'Source pending review'},format='json')
        self.assertEqual(response.status_code,200,response.data)
        response=self.client.post('/api/evidences/',{'name':'Forbidden','folder':str(self.b.folder_id)},format='json')
        self.assertEqual(response.status_code,403)
        response=self.client.patch(f'/api/evidences/{evidence.id}/',{'folder':str(self.b.folder_id)},format='json')
        self.assertEqual(response.status_code,403)
        evidence.refresh_from_db();self.assertEqual(evidence.folder_id,self.a.folder_id)
    def test_native_labels_require_authorized_folder(self):
        from core.models import FilteringLabel
        response=self.client.post('/api/filtering-labels/',{'label':'SCOPED','folder':str(self.a.folder_id)},format='json')
        self.assertEqual(response.status_code,201,response.data)
        self.assertEqual(FilteringLabel.objects.get(pk=response.data['id']).folder_id,self.a.folder_id)
        self.assertEqual(self.client.post('/api/filtering-labels/',{'label':'NO-SCOPE'},format='json').status_code,400)
        self.assertEqual(self.client.post('/api/filtering-labels/',{'label':'FOREIGN','folder':str(self.b.folder_id)},format='json').status_code,403)
    def test_upstream_control_lists_with_same_named_evidence_permissions(self):
        from core.models import AppliedControl, Evidence as CoreEvidence
        core_permission=RoleAssignment._resolve_permission(('view',CoreEvidence))
        khett_permission=RoleAssignment._resolve_permission(('view',Evidence))
        self.assertEqual(core_permission.content_type.app_label,'core')
        self.assertEqual(khett_permission.content_type.app_label,'khett')
        self.assertNotEqual(core_permission.pk,khett_permission.pk)
        own=AppliedControl.objects.create(name='Visible control',folder=self.a.folder)
        other=AppliedControl.objects.create(name='Other tenant control',folder=self.b.folder)
        foreign_evidence=CoreEvidence.objects.create(name='Private evidence',folder=self.b.folder)
        own.evidences.add(foreign_evidence)
        response=self.client.get('/api/applied-controls/')
        self.assertEqual(response.status_code,200)
        payload=response.content.decode()
        self.assertIn(str(own.id),payload)
        self.assertNotIn(str(other.id),payload)
        self.assertNotIn(str(foreign_evidence.id),payload)
    def test_tenant_reads_and_writes_fail_closed(self):
        for kind in ['dashboard','controls','evidence','findings','actions','audit','jobs','members','codex']:
            self.assertEqual(self.client.get(self.url(kind,self.b)).status_code,404,kind)
        self.assertEqual(self.client.post(self.url('jobs',self.b),{'domain':'iam'}).status_code,404)
        control=Control.objects.filter(organization=self.b).first()
        self.assertEqual(self.client.patch(self.url('controls')+str(control.id)+'/',{'status':'implemented'}).status_code,404)
    def test_roles_prevent_mutation_and_codex_access(self):
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.post(self.url('jobs'),{'domain':'iam'}).status_code,403)
        self.assertEqual(self.client.get(self.url('codex')).status_code,403)
        self.assertEqual(self.client.post(self.url('codex'),{'action':'login'}).status_code,403)
        self.assertEqual(self.client.get(self.url('controls')).status_code,200)
    def test_domain_catalog_and_reports(self):
        r=self.client.get(self.url('dashboard')).json()
        self.assertEqual(len(r['domains']),8);self.assertEqual(len(r['reports']),12);self.assertEqual(r['controls'],24)
    def test_encrypted_evidence_upload_download_and_cross_tenant_denial(self):
        text=b'Policy: privileged access reviewed quarterly.'
        r=self.client.post(self.url('evidence'),{'domain':'iam','file':SimpleUploadedFile('policy.txt',text)},format='multipart')
        self.assertEqual(r.status_code,201,r.data)
        e=Evidence.objects.get(pk=r.data['id']);self.assertEqual(read_evidence(e),text)
        stored=(Path(self.temp.name)/str(self.a.id)/str(e.id)).read_bytes();self.assertNotIn(text,stored)
        self.assertEqual(self.client.get(self.url('evidence')+str(e.id)+'/download/').content,text)
        self.assertEqual(self.client.get(self.url('evidence',self.b)+str(e.id)+'/download/').status_code,404)
        self.assertTrue(AuditEvent.objects.filter(action='evidence.uploaded').exists())
    def test_unsupported_upload_rejected(self):
        r=self.client.post(self.url('evidence'),{'domain':'iam','file':SimpleUploadedFile('run.exe',b'MZ')},format='multipart')
        self.assertEqual(r.status_code,400)
    def test_duplicate_jobs_and_invalid_domain_rejected(self):
        self.assertEqual(self.client.post(self.url('jobs'),{'domain':'iam'}).status_code,202)
        self.assertEqual(self.client.post(self.url('jobs'),{'domain':'iam'}).status_code,400)
        self.assertEqual(self.client.post(self.url('jobs'),{'domain':'invalid'}).status_code,400)
    def finding(self,org=None):
        org=org or self.a; job=AnalysisJob.objects.create(organization=org,domain='iam')
        return Finding.objects.create(organization=org,job=job,control=Control.objects.filter(organization=org,domain='iam').first(),title='Evidence gap',description='No operating evidence',recommendation='Obtain access review record')
    def test_review_requires_rationale_and_records_actor(self):
        f=self.finding();self.client.force_authenticate(self.auditor)
        url=self.url('findings')+str(f.id)+'/'
        self.assertEqual(self.client.patch(url,{'status':'accepted'}).status_code,400)
        r=self.client.patch(url,{'status':'accepted','review_note':'Verified the cited record.'})
        self.assertEqual(r.status_code,200,r.data);f.refresh_from_db();self.assertEqual(f.reviewed_by,self.auditor)
    def test_action_cannot_reference_other_tenant(self):
        f=self.finding(self.b)
        r=self.client.post(self.url('actions'),{'title':'Review','owner':'IT','due_date':'2026-12-01','finding':str(f.id)})
        self.assertEqual(r.status_code,400)
    def test_action_closure_requires_evidence(self):
        r=self.client.post(self.url('actions'),{'title':'Review','owner':'IT','due_date':'2026-12-01','status':'done'})
        self.assertEqual(r.status_code,400)
    def test_control_mass_assignment_cannot_move_tenant(self):
        c=Control.objects.filter(organization=self.a).first()
        r=self.client.patch(self.url('controls')+str(c.id)+'/',{'organization':str(self.b.id),'code':'ATTACK','status':'implemented'})
        self.assertEqual(r.status_code,200);c.refresh_from_db();self.assertEqual(c.organization,self.a);self.assertNotEqual(c.code,'ATTACK')
    def test_all_report_types_and_formats(self):
        self.finding()
        for key,_ in REPORTS:
            for fmt in ['pdf','docx','xlsx','csv']:
                body,ct=render_report(self.a,key,fmt)
                self.assertGreater(len(body),100,(key,fmt))
                if fmt=='pdf':self.assertTrue(body.startswith(b'%PDF'))
                elif fmt in ['docx','xlsx']:self.assertTrue(body.startswith(b'PK'))
                else:self.assertIn(b'KHETT',body)
    def test_reports_escape_formulas_and_html(self):
        Control.objects.filter(organization=self.a).update(title='=HYPERLINK("https://evil.example")')
        body,_=render_report(self.a,'consolidated','csv');self.assertIn(b"'=HYPERLINK",body)
        body,_=render_report(self.a,'consolidated','xlsx')
        from openpyxl import load_workbook
        b=load_workbook(io.BytesIO(body));self.assertTrue(b.active['C6'].value.startswith("'="))
    def test_arabic_and_french_reports(self):
        for lang in ['ar','fr']:
            for fmt in ['pdf','docx','xlsx','csv']:
                body,_=render_report(self.a,'executive',fmt,lang);self.assertGreater(len(body),100)
    def test_upstream_role_scope_matches_organization(self):
        ra=RoleAssignment.objects.get(user=self.analyst)
        self.assertEqual(ra.role.name,'BI-RL-ANA');self.assertEqual(list(ra.perimeter_folders.all()),[self.a.folder])
    def test_upstream_assets_remain_tenant_scoped(self):
        from core.models import Asset
        Asset.objects.create(name='Tenant A asset',folder=self.a.folder)
        secret=Asset.objects.create(name='Tenant B confidential asset',folder=self.b.folder)
        response=self.client.get('/api/assets/')
        self.assertEqual(response.status_code,200)
        self.assertNotIn(str(secret.id),str(response.data))
        self.assertNotIn('Tenant B confidential asset',str(response.data))
        self.assertEqual(self.client.get(f'/api/assets/{secret.id}/').status_code,404)
    def test_viewer_cannot_export_another_tenants_report(self):
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.get(f'/api/khett/{self.b.id}/reports/executive.pdf').status_code,404)
    def test_upstream_vendor_and_asset_report_scope(self):
        from core.models import Asset
        from tprm.models import Entity, EntityAssessment
        for org,name in [(self.a,'Allowed'),(self.b,'Confidential')]:
            Asset.objects.create(name=name+' asset',folder=org.folder)
            entity=Entity.objects.create(name=name+' vendor',folder=org.folder)
            EntityAssessment.objects.create(name=name+' assessment',entity=entity,folder=org.folder,conclusion='warning',maturity=2)
        for key,expected in [('vendors','Allowed vendor'),('assets','Allowed asset'),('continuity','Allowed asset'),('consolidated','Allowed vendor')]:
            body,_=render_report(self.a,key,'csv')
            self.assertIn(expected.encode(),body)
            self.assertNotIn(b'Confidential',body)
    def test_executive_report_is_summary_and_prioritizes_open_actions(self):
        Action.objects.create(organization=self.a,title='Completed action',status='done',owner='Reviewer',due_date='2026-12-01',notes='Reviewed record')
        Action.objects.create(organization=self.a,title='Pending action',status='open',owner='Reviewer',due_date='2026-12-15')
        body,_=render_report(self.a,'executive','csv')
        self.assertIn(b'Pending action',body)
        self.assertNotIn(b'Completed action',body)
        self.assertIn(b'IT Governance',body)
    def test_audit_is_append_only_through_api(self):
        event=AuditEvent.objects.filter(organization=self.a).first()
        self.assertEqual(self.client.patch(self.url('audit')+str(event.id)+'/',{'action':'tampered'}).status_code,403)
        self.assertEqual(self.client.delete(self.url('audit')+str(event.id)+'/').status_code,405)
