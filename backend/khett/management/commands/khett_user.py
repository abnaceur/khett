import os
import secrets
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from iam.models import User
from khett.models import Organization
from khett.services import add_member, audit

class Command(BaseCommand):
    help='Provision a local user; writes a random password to a private output file, never stdout'
    def add_arguments(self,parser):
        parser.add_argument('email'); parser.add_argument('--organization',required=True)
        parser.add_argument('--role',choices=['admin','analyst','auditor','viewer'],default='viewer')
        parser.add_argument('--password-output',required=True)
    def handle(self,*args,**options):
        validate_email(options['email'])
        org=Organization.objects.get(pk=options['organization'])
        if User.objects.filter(email__iexact=options['email']).exists(): raise CommandError('User exists; assign it through organization settings. Password not changed.')
        password=secrets.token_urlsafe(32)
        path=Path(options['password_output'])
        descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(descriptor,'w') as f: f.write(password+'\n')
        user=User.objects.create_user(email=options['email'],password=password)
        add_member(org,user,options['role']); audit(org,None,'user.provisioned',user.id,role=options['role'])
        self.stdout.write('User created. Read the password from the private output file and transfer it securely.')
