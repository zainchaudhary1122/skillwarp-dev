import os
import json
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.shortcuts import get_object_or_404
from .models import *
from django.contrib.auth.models import Group
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from users.config import IsAllMembers, IsManagerOrSuperUser, IsSuperUser, IsSupportUser, IsManager
from rest_framework import status
from .serializers import *
from dotenv import load_dotenv
from django.contrib.auth import authenticate
from django.template.loader import render_to_string
from django.core.mail import send_mail
from datetime import datetime
from messenger import email_messenger
from django.contrib.auth import get_user_model
from rest_framework.generics import *
from .cipher import *
import uuid
import logging

User = get_user_model()
logger = logging.getLogger(__name__)
load_dotenv()

class InitialOnboardAPIView(APIView):
    serializer_class = OnboardOrgSerializer

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.EMAIL_SERVICE = email_messenger.EmailService()

    def post(self, request):
        try:
            serializer = self.serializer_class(data=request.data)
            if serializer.is_valid(raise_exception=True):
                serializer.save()

                email = request.data.get("org_admin_email")
                company_name = request.data.get("org_name")

                token = do_encode(data=email)

                onboard_link = reset_url = settings.ORG_ONBOARD_EMAIL["REDIRECT_URL"].format(token)

                message = render_to_string(
                    "messenger/initial_onboard_email.html",
                    {"link": onboard_link, "company_name": company_name}
                )

                subject = settings.ORG_ONBOARD_EMAIL["EMAIL_SUBJECT"]
                execute_email = self.EMAIL_SERVICE.send_email(
                    email=email,
                    subject=subject,
                    message=message
                )
                if not execute_email:
                    return Response({
                        'error': f'Unable to sent email to the user: `{user.email}`',
                    }, status=status.HTTP_400_BAD_REQUEST)

                return Response(data=serializer.data, status=status.HTTP_201_CREATED)

            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class OnboardOrgAPIView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationSerializer
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    def post(self, request):
        try:
            user = request.user
            serializer = self.serializer_class(data=request.data)
            if serializer.is_valid(raise_exception=True):
                serializer.save(user=user)
                return Response(
                    serializer.data,
                    status=status.HTTP_201_CREATED
                )

        except Exception as e:
            return Response({
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def patch(self, request):
        try:
            user = request.user
            OrgObj = Organization.objects.filter(user=user).first()
            serializer = self.serializer_class(OrgObj, request.data, partial=True)
            if serializer.is_valid(raise_exception=True):
                serializer.save()
                return Response(
                    serializer.data,
                    status=status.HTTP_201_CREATED
                )

        except Exception as e:
            return Response({
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class MailOnSubmissionAPiView(APIView):
    permission_classes = [IsAuthenticated]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.EMAIL_SERVICE = email_messenger.EmailService()

    def post(self, request):
        try:
            user = request.user
            orgObj = Organization.objects.filter(user=user).first()

            OnboardOrgObj = OnboardOrg.objects.filter(user=user).first()
            if OnboardOrgObj.submission_status:
                return Response({
                    "message": "Email is already sent to the admin and client!"
                }, status=status.HTTP_200_OK)

            def emailHandler(email, subject, message):
                execute_email = self.EMAIL_SERVICE.send_email(
                    email=email,
                    subject=subject,
                    message=message
                )
                if execute_email:
                    return True
                return Response({
                    'error': f'Unable to sent email to the user: `{email}`',
                }, status=status.HTTP_400_BAD_REQUEST)


            admin_user = User.objects.filter(is_superuser=True).first()
            email_admin = admin_user.email
            subject_admin = settings.ORG_ONBOARD_EMAIL["ADMIN_EMAIL_SUBJECT"]
            message_admin = render_to_string(
                "messenger/org_onboard_admin_email.html",
                {
                    "org": orgObj,
                    "admin_panel_link": settings.ORG_ONBOARD_EMAIL["ADMIN_DASHBOARD_LINK"]
                }
            )
            emailHandler(email_admin, subject_admin, message_admin)

            # sending confirmation email to the client
            client_email = user.email
            client_subject = settings.ORG_ONBOARD_EMAIL["CLIENT_CONFIRMATION_EMAIL_SUBJECT"]
            client_message = message_admin = render_to_string(
                "messenger/onboard_confirmed_email.html",
                {
                    "org": orgObj
                }
            )
            emailHandler(client_email, client_subject, client_message)

            OnboardOrgObj.submission_status = True
            OnboardOrgObj.save()

            return Response({
                "message": "Email has been sent to the Admin and Client"
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class OrgRequestsAPIView(ListAPIView):
    """
    API Purpose:
    1- all the pending org requests if is_completed = False
    2- all the approved org's if is_completed = True
    """
    permission_classes = [IsAllMembers]
    serializer_class = OrganizationListSerializer

    def get_queryset(self):
        user = self.request.user
        is_completed = self.request.query_params.get("is_completed", "false").lower() == "true"

        orgs = Organization.objects.filter(
            user__onboard_org_user__submission_status=True,
            user__onboard_org_user__request_completed=is_completed,
        ).select_related("user")

        if user.is_superuser:
            return orgs
        elif user.groups.filter(name="Manager").exists():
            return orgs.filter(user__onboard_org_user__assigned_manager=user)
        elif user.groups.filter(name="Support Member").exists():
            return orgs.filter(user__onboard_org_user__assigned_support=user)
        return orgs.none()

class AssignOrgRequestAPIView(APIView):
    """
    Purpose:
    1- To assign the specific organization request to the other role user.
    Functionalities:
    - Super Admin can assign to Manager.
    - Manager can assign to Support.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = OrgAssignSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)

        org_id = serializer.validated_data["organization_id"]
        assigned_user_id = serializer.validated_data["assigned_user_id"]

        # Get Organization
        OrgObj = get_object_or_404(Organization, id=org_id)

        # Find the related OnboardOrg via the same user
        onboard_org = get_object_or_404(OnboardOrg, user=OrgObj.user)
        assigned_user = get_object_or_404(User, id=assigned_user_id)

        if IsSuperUser().has_permission(request, self):
            if not assigned_user.groups.filter(name="Manager").exists():
                return Response({"detail": "Assigned user must be a Manager."}, status=400)
            onboard_org.assigned_manager = assigned_user
            onboard_org.save()
            return Response({"detail": f"Organization assigned to Manager {assigned_user.username}"})

        elif IsManager().has_permission(request, self):
            if not assigned_user.groups.filter(name="Support Member").exists():
                return Response({"detail": "Assigned user must be a Support Member."}, status=400)
            onboard_org.assigned_support = assigned_user
            onboard_org.save()
            return Response({"detail": f"Organization assigned to Support {assigned_user.username}"})

        else:
            return Response({"detail": "You do not have permission to assign organizations."}, status=403)

class LiveOrgListAPIView(ListAPIView):
    """
    Purpose:
    1- To list all the live organizations
    """
    permission_classes = [IsAllMembers]
    serializer_class = OrganizationListSerializer

    def get_queryset(self):
        return Organization.objects.filter(
            user__onboard_org_user__is_live=True
        ).select_related("user")

class MakeOrgLiveAPIView(UpdateAPIView):
    """
    Purpose:
    1- To set organization as status to live - is_live = True
    """
    permission_classes = [IsAuthenticated]
    serializer_class = OrgLiveApproveSerializer

    def update(self, request, *args, **kwargs):
        try:
            serializer = self.serializer_class(data=request.data)
            serializer.is_valid(raise_exception=True)

            organization_id = serializer.validated_data["organization_id"]
            onboard_org = get_object_or_404(OnboardOrg, user__organization__id=organization_id)

            onboard_org.is_live = True
            onboard_org.save()

            return Response(
                {"message": f"Organization {organization.orgName} is now live."},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response({
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ApproveOrgAPIView(UpdateAPIView):
    """
    Purpose:
    1- To set organization as status to approved - request_completed = True
    """
    permission_classes = [IsSuperUser]
    serializer_class = OrgLiveApproveSerializer

    def update(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            organization_id = serializer.validated_data["organization_id"]
            onboard_org = get_object_or_404(OnboardOrg, user__organization__id=organization_id)

            onboard_org.request_completed = True
            onboard_org.save(update_fields=["request_completed"])

            return Response(
                {"message": f"Organization {onboard_org.org_name} has been approved."},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response({
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


















