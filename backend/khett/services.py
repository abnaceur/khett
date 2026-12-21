from django.db import transaction
from iam.models import Folder, Role, RoleAssignment
from .models import Organization, Membership, Control, AuditEvent
from .catalog import CONTROLS

def audit(org, actor, action, target='', **detail):
    return AuditEvent.objects.create(organization=org, actor=actor, action=action, target=str(target), detail=detail)

@transaction.atomic
def add_member(org, user, role):
    member, _ = Membership.objects.get_or_create(organization=org, user=user, defaults={'role': role})
    mapping = {'admin':'BI-RL-DMA', 'analyst':'BI-RL-ANA', 'auditor':'BI-RL-AUD', 'viewer':'BI-RL-AUD'}
    assignment = member.assignment or RoleAssignment(folder=Folder.get_root_folder(), user=user)
    assignment.role = Role.objects.get(name=mapping[role])
    assignment.is_recursive = True
    assignment.save()
    assignment.perimeter_folders.set([org.folder])
    member.role = role
    member.assignment = assignment
    member.save()
    return member

@transaction.atomic
def create_org(name, owner, is_demo=False):
    folder = Folder.objects.create(name=name, parent_folder=Folder.get_root_folder())
    org = Organization.objects.create(name=name, folder=folder, is_demo=is_demo)
    add_member(org, owner, 'admin')
    for domain, entries in CONTROLS.items():
        for code, title, keywords, framework in entries:
            Control.objects.create(organization=org, code=code, domain=domain, title=title, keywords=keywords, framework=framework)
    audit(org, owner, 'organization.created', org.id)
    return org
