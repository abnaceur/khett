"""Apply a narrow compatibility fix to the pinned community backend at build time.

Django permission codenames are unique per content type, not globally. KHETT and
upstream both define Evidence; the model-aware IAM resolver must distinguish them.
This preserves permission records, role grants and the existing folder checks.
"""
from pathlib import Path

path = Path('/code/iam/models.py')
source = path.read_text()
old = '''        permission = Permission.objects.get(codename=codename)
        return permission
'''
new = '''        permission = Permission.objects.get(
            codename=codename,
            content_type__app_label=model._meta.app_label,
            content_type__model=model._meta.model_name,
        )
        return permission
'''
if source.count(old) != 1:
    raise RuntimeError('Review the pinned IAM permission resolver before applying the KHETT patch.')
source = source.replace(old, new)
old = '''        if perm_prefix == "add" and model is FilteringLabel:
            # If the `user` has the `"add_filteringlabel"` permission on any folder.
            # Then he can add a `FilteringLabel` in ALL the folders (in any folder).
            stored_assignments, _ = RoleAssignment._get_permission_grant_sources(
                user, perm
            )
            return stored_assignments.exists()

'''
if source.count(old) != 1:
    raise RuntimeError('Review the pinned label permission exception before applying the KHETT patch.')
source = source.replace(old, '')
path.write_text(source)

# Native create/update operations also resolve model permissions in the shared
# serializer. Qualify that lookup just like the IAM resolver above.
path = Path('/code/core/serializers.py')
source = path.read_text()
old = '''                codename=f"{action}_{model._meta.model_name}",
'''
new = '''                codename=f"{action}_{model._meta.model_name}",
                content_type__app_label=model._meta.app_label,
                content_type__model=model._meta.model_name,
'''
if source.count(old) != 1:
    raise RuntimeError('Review the pinned serializer permission resolver before applying the KHETT patch.')
source = source.replace(old, new)
old = '        logger.debug("validated data", **validated_data)'
if source.count(old) != 1:
    raise RuntimeError('Review the pinned serializer logging before applying the KHETT patch.')
source = source.replace(old, '        logger.debug("Creating record", model=self.Meta.model._meta.label)')
old = '''class FilteringLabelWriteSerializer(BaseModelSerializer):
    class Meta:
        model = FilteringLabel
        exclude = ["folder"]'''
new = '''class FilteringLabelWriteSerializer(BaseModelSerializer):
    folder = serializers.PrimaryKeyRelatedField(queryset=Folder.objects.all(), required=True)

    class Meta:
        model = FilteringLabel
        fields = "__all__"'''
if source.count(old) != 1:
    raise RuntimeError('Review the pinned label serializer before applying the KHETT patch.')
source = source.replace(old, new)
path.write_text(source)

path = Path('/code/core/permissions.py')
source = path.read_text()
old = '        perm = Permission.objects.get(codename=_codename)'
new = '''        perm = Permission.objects.get(
            codename=_codename,
            content_type__app_label=obj._meta.app_label,
            content_type__model=obj._meta.model_name,
        )'''
if source.count(old) != 1:
    raise RuntimeError('Review the pinned object permission resolver before applying the KHETT patch.')
path.write_text(source.replace(old, new))
