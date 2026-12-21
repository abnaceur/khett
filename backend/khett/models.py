import uuid
from django.conf import settings
from django.db import models

class Record(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        abstract = True

class Organization(Record):
    name = models.CharField(max_length=180)
    folder = models.OneToOneField('iam.Folder', on_delete=models.PROTECT)
    is_demo = models.BooleanField(default=False)

class Membership(Record):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=[(x,x) for x in ['admin','analyst','auditor','viewer']])
    assignment = models.OneToOneField('iam.RoleAssignment', null=True, on_delete=models.SET_NULL)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['organization','user'], name='khett_unique_member')]

class Scoped(Record):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    class Meta:
        abstract = True

class Control(Scoped):
    code = models.CharField(max_length=40)
    domain = models.CharField(max_length=40)
    title = models.CharField(max_length=250)
    keywords = models.TextField()
    framework = models.CharField(max_length=250, blank=True)
    status = models.CharField(max_length=20, default='not_assessed', choices=[(x,x) for x in ['not_assessed','in_progress','implemented','not_applicable']])
    owner = models.CharField(max_length=180, blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=['organization','code'], name='khett_unique_control')]

class Evidence(Scoped):
    title = models.CharField(max_length=250)
    domain = models.CharField(max_length=40)
    filename = models.CharField(max_length=250)
    sha256 = models.CharField(max_length=64)
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=20, default='uploaded')
    # Content and extracted passages are encrypted using a deployment key.
    encrypted_text = models.TextField(blank=True)
    pages = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=500, blank=True)

class AnalysisJob(Scoped):
    domain = models.CharField(max_length=40)
    status = models.CharField(max_length=20, default='queued')
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    mode = models.CharField(max_length=80, blank=True)
    error = models.CharField(max_length=500, blank=True)
    summary = models.TextField(blank=True)

class Finding(Scoped):
    job = models.ForeignKey(AnalysisJob, on_delete=models.CASCADE)
    control = models.ForeignKey(Control, on_delete=models.PROTECT)
    title = models.CharField(max_length=250)
    description = models.TextField()
    recommendation = models.TextField()
    severity = models.CharField(max_length=20, default='medium')
    status = models.CharField(max_length=20, default='draft', choices=[(x,x) for x in ['draft','accepted','dismissed','remediated']])
    citations = models.JSONField(default=list)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    review_note = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True)

class Action(Scoped):
    finding = models.ForeignKey(Finding, null=True, on_delete=models.PROTECT)
    title = models.CharField(max_length=250)
    owner = models.CharField(max_length=180)
    due_date = models.DateField()
    status = models.CharField(max_length=20, default='open', choices=[(x,x) for x in ['open','in_progress','done']])
    notes = models.TextField(blank=True)

class AuditEvent(Scoped):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=80)
    target = models.CharField(max_length=100, blank=True)
    detail = models.JSONField(default=dict)
    class Meta:
        ordering = ['-created_at']
