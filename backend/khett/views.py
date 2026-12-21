import hashlib
from pathlib import Path
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from iam.models import User
from .models import Organization, Membership, Control, Evidence, AnalysisJob, Finding, Action, AuditEvent
from .serializers import ControlSerializer, EvidenceSerializer, FindingSerializer, ActionSerializer, JobSerializer, AuditSerializer, MemberSerializer
from .catalog import DOMAINS, REPORTS
from .services import create_org, add_member, audit
from .crypto import read_evidence, write_evidence

DOMAIN_IDS = {d[0] for d in DOMAINS}

def domain(value):
    if value not in DOMAIN_IDS:
        raise ValidationError({'domain':'Select a governance domain.'})
    return value

class Authenticated(APIView):
    permission_classes = [IsAuthenticated]

class Organizations(Authenticated):
    def get(self, request):
        orgs = Organization.objects.all() if request.user.is_superuser else Organization.objects.filter(membership__user=request.user)
        return Response([{'id':str(o.id),'name':o.name,'is_demo':o.is_demo,'folder':str(o.folder_id), 'role':'admin' if request.user.is_superuser else Membership.objects.get(organization=o,user=request.user).role} for o in orgs.order_by('created_at')])
    def post(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied('Only a platform administrator can create organizations.')
        name = str(request.data.get('name','')).strip()
        if not name or len(name)>180:
            raise ValidationError({'name':'A name of 1–180 characters is required.'})
        org = create_org(name, request.user)
        return Response({'id':str(org.id),'name':org.name}, status=201)

class ScopedView(Authenticated):
    def organization(self, request, org_id, roles=None):
        org = get_object_or_404(Organization, pk=org_id)
        if request.user.is_superuser:
            return org
        membership = get_object_or_404(Membership, organization=org, user=request.user)
        if roles and membership.role not in roles:
            raise PermissionDenied('Your role cannot perform this operation.')
        return org

class Dashboard(ScopedView):
    def get(self, request, org_id):
        org = self.organization(request, org_id)
        controls = Control.objects.filter(organization=org)
        evidence = Evidence.objects.filter(organization=org)
        findings = Finding.objects.filter(organization=org)
        domains = []
        for key, en, ar, fr in DOMAINS:
            c = controls.filter(domain=key)
            domains.append({'id':key,'name':en,'ar':ar,'fr':fr,'controls':c.count(),'implemented':c.filter(status='implemented').count(),'evidence':evidence.filter(domain=key).count(),'open_findings':findings.filter(control__domain=key,status__in=['draft','accepted']).count()})
        return Response({'organization':org.name,'domains':domains,'reports':[{'id':k,'name':v} for k,v in REPORTS], 'evidence':evidence.count(),'findings':findings.filter(status__in=['draft','accepted']).count(),'actions':Action.objects.filter(organization=org).exclude(status='done').count(),'controls':controls.count(),'implemented':controls.filter(status='implemented').count(),'jobs':JobSerializer(AnalysisJob.objects.filter(organization=org).order_by('-created_at')[:10],many=True).data})

class Records(ScopedView):
    types = {'controls':(Control,ControlSerializer),'evidence':(Evidence,EvidenceSerializer),'findings':(Finding,FindingSerializer),'actions':(Action,ActionSerializer),'audit':(AuditEvent,AuditSerializer),'jobs':(AnalysisJob,JobSerializer),'members':(Membership,MemberSerializer)}
    def get(self, request, org_id, kind):
        org = self.organization(request, org_id)
        if kind not in self.types:
            raise ValidationError('Unknown resource.')
        model, serializer = self.types[kind]
        q = model.objects.filter(organization=org).order_by('-created_at')
        d = request.query_params.get('domain')
        if d and kind in ['controls','evidence','jobs','findings']:
            q=q.filter(**{'control__domain' if kind=='findings' else 'domain':domain(d)})
        return Response(serializer(q[:1000],many=True).data)

    @transaction.atomic
    def post(self, request, org_id, kind):
        org = self.organization(request, org_id, ['admin','analyst'])
        if kind=='evidence':
            f = request.FILES.get('file')
            if not f or f.size > 20*1024*1024 or f.size==0:
                raise ValidationError({'file':'Upload a nonempty document of at most 20 MB.'})
            filename = Path(f.name).name[:250]
            if Path(filename).suffix.lower() not in ['.pdf','.docx','.txt','.md','.csv','.xlsx']:
                raise ValidationError({'file':'Supported formats: PDF, DOCX, TXT, MD, CSV, XLSX.'})
            data = f.read()
            title = str(request.data.get('title') or filename).strip()[:250]
            item = Evidence.objects.create(organization=org, title=title, filename=filename, domain=domain(request.data.get('domain')), size=len(data), sha256=hashlib.sha256(data).hexdigest(), uploaded_by=request.user)
            write_evidence(item, data)
            audit(org,request.user,'evidence.uploaded',item.id,sha256=item.sha256)
            return Response(EvidenceSerializer(item).data,status=201)
        if kind=='jobs':
            d=domain(request.data.get('domain'))
            # Lock organization to prevent concurrent duplicate analysis submissions.
            Organization.objects.select_for_update().get(pk=org.pk)
            if AnalysisJob.objects.filter(organization=org,domain=d,status__in=['queued','running']).exists():
                raise ValidationError('An analysis is already queued or running for this domain.')
            job=AnalysisJob.objects.create(organization=org,domain=d,requested_by=request.user)
            audit(org,request.user,'analysis.queued',job.id,domain=d)
            return Response(JobSerializer(job).data,status=202)
        if kind=='actions':
            s=ActionSerializer(data=request.data,context={'organization':org})
            s.is_valid(raise_exception=True)
            item=s.save(organization=org)
            audit(org,request.user,'action.created',item.id)
            return Response(s.data,status=201)
        if kind=='members':
            self.organization(request,org_id,['admin'])
            role=request.data.get('role')
            if role not in ['admin','analyst','auditor','viewer']:
                raise ValidationError({'role':'Invalid role.'})
            user=get_object_or_404(User,email__iexact=request.data.get('email',''))
            # Platform admins provision identities; organization admins only assign existing identities.
            Organization.objects.select_for_update().get(pk=org.pk)
            if role!='admin' and Membership.objects.filter(organization=org,user=user,role='admin').exists() and Membership.objects.filter(organization=org,role='admin').count()==1:
                raise ValidationError('The organization must retain at least one administrator.')
            member=add_member(org,user,role)
            audit(org,request.user,'membership.assigned',member.id,email=user.email,role=role)
            return Response(MemberSerializer(member).data,status=201)
        raise PermissionDenied('Creation is not supported for this resource.')

class Detail(ScopedView):
    @transaction.atomic
    def patch(self, request, org_id, kind, item_id):
        org=self.organization(request,org_id,['admin','analyst','auditor'] if kind=='findings' else ['admin','analyst'])
        if kind not in ['controls','findings','actions']:
            raise PermissionDenied()
        model,serializer=Records.types[kind]
        item=get_object_or_404(model.objects.select_for_update(),pk=item_id,organization=org)
        s=serializer(item,data=request.data,partial=True,context={'organization':org})
        s.is_valid(raise_exception=True)
        before={k:str(getattr(item,k,'')) for k in s.validated_data}
        if kind=='findings':
            if not str(request.data.get('review_note','')).strip():
                raise ValidationError({'review_note':'Explain your review decision.'})
            if request.data.get('status') not in ['accepted','dismissed','remediated']:
                raise ValidationError({'status':'Select a review decision.'})
            s.save(reviewed_by=request.user,reviewed_at=timezone.now())
        else:
            s.save()
        audit(org,request.user,f'{kind}.updated',item.id,before=before,after={k:str(v) for k,v in s.validated_data.items()})
        return Response(s.data)

class EvidenceDownload(ScopedView):
    def get(self,request,org_id,item_id):
        org=self.organization(request,org_id)
        item=get_object_or_404(Evidence,pk=item_id,organization=org)
        audit(org,request.user,'evidence.downloaded',item.id)
        response=HttpResponse(read_evidence(item),content_type='application/octet-stream')
        from django.utils.http import content_disposition_header
        response['Content-Disposition']=content_disposition_header(True,item.filename)
        response['Cache-Control']='no-store'
        response['X-Content-Type-Options']='nosniff'
        return response

class Report(ScopedView):
    def get(self,request,org_id,report_id,fmt):
        org=self.organization(request,org_id)
        if report_id not in dict(REPORTS) or fmt not in ['pdf','docx','xlsx','csv']:
            raise ValidationError('Unsupported report or format.')
        from .reports import render_report
        body,content_type=render_report(org,report_id,fmt,request.query_params.get('lang','en'))
        audit(org,request.user,'report.exported',report_id,format=fmt)
        response=HttpResponse(body,content_type=content_type)
        response['Content-Disposition']=f'attachment; filename="KHETT-{report_id}.{fmt}"'
        response['Cache-Control']='no-store'
        return response

class CodexConnection(ScopedView):
    def call_service(self,org,action,method):
        import httpx
        from django.conf import settings
        token=Path(settings.KHETT_SERVICE_TOKEN_FILE).read_text().strip()
        try:
            r=httpx.request(method,f'http://codex:8020/{org.id}/{action}',headers={'Authorization':'Bearer '+token},timeout=40)
            data=r.json()
            return Response(data,status=r.status_code,headers={'Cache-Control':'no-store'})
        except (httpx.HTTPError,ValueError):
            return Response({'detail':'Codex connector is unavailable. Please retry.'},status=503,headers={'Cache-Control':'no-store'})
    def get(self,request,org_id):
        org=self.organization(request,org_id,['admin'])
        return self.call_service(org,'status','GET')
    def post(self,request,org_id):
        org=self.organization(request,org_id,['admin'])
        action=request.data.get('action')
        if action not in ['login','logout']: raise ValidationError('Choose login or logout.')
        result=self.call_service(org,action,'POST')
        audit(org,request.user,'codex.'+action,status=result.status_code)
        return result
