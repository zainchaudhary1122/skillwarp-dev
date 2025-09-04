from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta
from django.db import models

# Create your models here.
class User(AbstractUser):
    profile_image = models.CharField(blank=True, null=True)
    mobile = models.IntegerField(null=True, blank=True)
    reset_password_token = models.CharField(null=True, blank=True, max_length=255)
    reset_password_token_created_at = models.DateTimeField(null=True, blank=True)
    is_org = models.BooleanField(default=False)

    @property
    def has_reset_password_token_expired(self):
        expiration_time = self.reset_password_token_created_at + timedelta(minutes=30)
        return expiration_time <= timezone.now()

    def update_reset_password_token(self, token):
        self.reset_password_token = token
        self.reset_password_token_created_at = timezone.now()
        self.save()

    def __str__(self):
        return self.username

class OnboardOrg(models.Model):
    user = models.ForeignKey(User, related_name="onboard_org_user", on_delete=models.CASCADE, null=True)
    org_name = models.CharField(null=True, blank=True)
    org_admin_email = models.CharField(null=True, blank=True)
    submission_status = models.BooleanField(default=False) # When user submit(dispatch) the requested form to admin/support
    request_completed = models.BooleanField(default=False) # Use this param to `approve` org request(after payment done)
    is_live = models.BooleanField(default=False) # Use this param to `live` org after complete the deployment of requested ORG (Finall Stage)

    assigned_manager = models.ForeignKey(
        User,
        related_name="manager_org_requests",
        null=True, blank=True,
        on_delete=models.SET_NULL
    )
    assigned_support = models.ForeignKey(
        User,
        related_name="support_org_requests",
        null=True, blank=True,
        on_delete=models.SET_NULL
    )


