from django.urls import path
from .views import *

urlpatterns = [
    path("initial-onboard/", InitialOnboardAPIView.as_view(), name="initial-onboard"),
    path("onboard/", OnboardOrgAPIView.as_view(), name="create-update-onboard"),
    path("onboard-admin-client-email/", MailOnSubmissionAPiView.as_view(), name="org-onboard-admin-email"),
    path("list-org-requests/", OrgRequestsAPIView.as_view(), name="list-org-requests"),
    path("org-assign/", AssignOrgRequestAPIView.as_view(), name="org-assign-to-member"),
    path("all-active-orgs/", LiveOrgListAPIView.as_view(), name="all-active-organizations"),
    path("set-org-live/", MakeOrgLiveAPIView.as_view(), name="set-org-as-live"),
    path("set-org-approved/", ApproveOrgAPIView.as_view(), name="set-org-as-approved"),

]