from django.db import models
from users.models import OnboardOrg
from phonenumber_field.modelfields import PhoneNumberField

class Organization(models.Model):
    MALE = 'Male'
    FEMALE = 'Female'
    OTHER = 'Other'

    GENDER_CHOICES = [
        (MALE, 'Male'),
        (FEMALE, 'Female'),
        (OTHER, 'Other'),
    ]

    user = models.ForeignKey('users.User', related_name="onboard_org_user_ref", on_delete=models.CASCADE, null=True)
    orgName = models.CharField(null=True, blank=True)
    orgEmail = models.CharField(null=True, blank=True)
    orgSupportEmail = models.CharField(null=True, blank=True)
    orgDescription = models.TextField(null=True, blank=True)
    orgLogo = models.CharField(null=True, blank=True)
    orgRegion = models.CharField(null=True, blank=True)
    orgCountry = models.CharField(null=True, blank=True)
    orgColorScheme = models.CharField(null=True, blank=True)
    orgDomain = models.CharField(null=True, blank=True)
    # Organization Admin details
    orgAdminName = models.CharField(null=True, blank=True)
    orgAdminRegion = models.CharField(null=True, blank=True)
    orgAdminCountry = models.CharField(null=True, blank=True)
    orgAdminPhone = PhoneNumberField(null=True, blank=True, unique=True)
    orgAdminGender = models.CharField(max_length=10, choices=GENDER_CHOICES, null=True, blank=True)
    plan = models.CharField(null=True, blank=True)

class OrgAssignment(models.Model):
    onboard_org = models.ForeignKey(OnboardOrg, on_delete=models.CASCADE, related_name="assignments")
    assigned_to = models.ForeignKey('users.User', on_delete=models.CASCADE, related_name="org_assignments")
    assigned_by = models.ForeignKey('users.User', on_delete=models.SET_NULL, null=True, related_name="given_assignments")
    created_at = models.DateTimeField(auto_now_add=True)