from rest_framework import serializers
from .models import Control, Evidence, Finding, Action, AnalysisJob, AuditEvent, Membership

class ControlSerializer(serializers.ModelSerializer):
    class Meta:
        model = Control
        fields = '__all__'
        read_only_fields = ['organization','code','domain','title','keywords','framework']

class EvidenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Evidence
        exclude = ['encrypted_text']
        read_only_fields = [f.name for f in Evidence._meta.fields]

class FindingSerializer(serializers.ModelSerializer):
    control_code = serializers.CharField(source='control.code', read_only=True)
    domain = serializers.CharField(source='control.domain', read_only=True)
    class Meta:
        model = Finding
        fields = '__all__'
        read_only_fields = [f.name for f in Finding._meta.fields if f.name not in ['status','review_note']]

class ActionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Action
        fields = '__all__'
        read_only_fields = ['organization']
    def validate_finding(self, value):
        if value and str(value.organization_id) != str(self.context['organization'].id):
            raise serializers.ValidationError('Finding is outside this organization.')
        return value
    def validate(self, data):
        if data.get('status') == 'done' and not data.get('notes', getattr(self.instance, 'notes', '')):
            raise serializers.ValidationError({'notes':'Record closure evidence before completing an action.'})
        return data

class JobSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalysisJob
        fields = '__all__'

class AuditSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source='actor.email', default='system', read_only=True)
    class Meta:
        model = AuditEvent
        fields = '__all__'

class MemberSerializer(serializers.ModelSerializer):
    email = serializers.CharField(source='user.email', read_only=True)
    class Meta:
        model = Membership
        fields = ['id','email','role','user']
