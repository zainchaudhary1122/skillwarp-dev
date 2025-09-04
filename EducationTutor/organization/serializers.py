from rest_framework import serializers
from .models import *

class OnboardOrgSerializer(serializers.ModelSerializer):
    class Meta:
        model = OnboardOrg
        fields = ['id', 'org_name', 'org_admin_email']


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = '__all__'

class OrganizationListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = [
            'id',
            'user',
            'orgName',
            'orgEmail',
            'orgRegion',
            'orgDomain',
            'orgAdminName',
            'plan'
        ]

class OrgAssignSerializer(serializers.Serializer):
    organization_id = serializers.IntegerField()
    assigned_user_id = serializers.IntegerField()

class OrgLiveApproveSerializer(serializers.Serializer):
    organization_id = serializers.IntegerField()
