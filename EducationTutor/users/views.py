import os
import json
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import *
from django.contrib.auth.models import Group
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework import status
from .serializers import *
from dotenv import load_dotenv
from django.contrib.auth import authenticate
from django.template.loader import render_to_string
from django.core.mail import send_mail
from datetime import datetime
import uuid
import logging
from .utils import *
from .config import IsSuperUser
from messenger import email_messenger

logger = logging.getLogger(__name__)
load_dotenv()

class CreateUserAPIView(APIView):
    """
    API view to handle user registration.
    """
    def initial(self, request, *args, **kwargs):
        """
        Dynamically enforce authentication if is_onboard_req is not provided (which means this is request
        from the admin panel).
        """
        super().initial(request, *args, **kwargs)  # Call DRF's initial setup
        is_onboard_req = request.data.get('is_onboard_req', '')
        if not is_onboard_req:  # If no token, enforce authentication
            self.permission_classes = [IsSuperUser]
            self.check_permissions(request)  # Explicitly check permissions here

    def post(self, request):
        """
        Create a new user in the system from provided full name, email, and password.
        The method attempts to split the full name into first and last names,
        create a user, serialize the user data, and return appropriate HTTP responses.
        """
        try:
            username = request.data.get('username')
            email = request.data.get('email')
            password = request.data.get('password')
            confirm_password = request.data.get('confirm_password')
            role = request.data.get('role')
            is_onboard_req = request.data.get('is_onboard_req') # only in case, where org requested member will register

            try:
                check_user = User.objects.filter(email=email).first()
                if check_user:
                    return Response({"error": "Email Already exist"}, status=status.HTTP_400_BAD_REQUEST)
            except:
                pass

            if password != confirm_password:
                return Response({"error": "Passwords don't match"}, status=status.HTTP_400_BAD_REQUEST)

            user_data = {
                'username': f"{username}_{uuid.uuid4().hex}",
                'email': email,
                'password': password,
                'first_name': '',
                'last_name': '',
            }
            def add_to_group(user):
                try:
                    manager_group = Group.objects.get(name=role)
                    user.groups.add(manager_group)
                    logger.info(f"User added to group {manager_group.name}")
                    return None
                except Exception as e:
                    raise e

            serializer = UserSerializer(data=user_data)
            if serializer.is_valid():
                user = serializer.save()

                if is_onboard_req:
                    user.is_org = True
                    user.is_staff = False
                    user.save()
                    if not self.AddOnboardOrg(user):
                        logger.error(f"The user {user.email} organization is not attached with onboardOrg Model")
                else:
                    # it will not added on the onboard client request
                    add_to_group(user=user)

                return Response(data=serializer.data, status=status.HTTP_201_CREATED)
            else:
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response({
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @staticmethod
    def AddOnboardOrg(user):
        email = user.email
        Obj = OnboardOrg.objects.filter(org_admin_email=email).first()
        if Obj:
            try:
                Obj.user = user
                Obj.save()
                logger.info(f"User {user.email} organization is `successfully` attached with onboardOrg Model")
                return True
            except Exception as e:
                logger.error(f"Error attaching the user to the OnboardOrg: --> {str(e)}")
                return False
        return False

class LoginUserAPIView(APIView):
    """
    API view to handle user login requests.
    """
    def post(self, request):
        """
        Authenticate a user based on username and password.

        If authentication is successful, serialize the user data and return it.
        If not, return a 404 not found response indicating the user could not be authenticated.
        """
        try:
            email = request.data.get('email')
            password = request.data.get('password')

            user = User.objects.get(email=email)
            username = user.username

            if not user.is_active:
                return Response({"error": 'Your account is not active yet. Please do contact with admin'}, status=status.HTTP_400_BAD_REQUEST)

            user = authenticate(username=username, password=password)

            if user is not None:
                user.last_login = datetime.now()
                user.save()
                serializer = UserSerializer(user)
                response_data = serializer.data
                logger.info(f"User `{username}` logged-in successfully!")
                return Response(data=response_data, status=status.HTTP_200_OK)
            else:
                return Response({"message": 'Invalid Credentials! '}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class ResetPasswordAPIView(APIView):
    """
    API view to handle password reset requests for users.
    """
    def __init__(self):
        self.EMAIL_SERVICE = email_messenger.EmailService()

    def post(self, request):
        """
        Handles POST request to reset a user's password.

        The method checks if an email is provided, finds the user with that email,
        generates a reset token, and sends a password reset email.
        """
        try:
            # Extract email from request data
            email = request.data.get('email')

            # Check if the email was provided
            if email is not None:
                # Query the database for users with the given email
                users = User.objects.filter(email=email)
                if users.exists():
                    user = users.first()

                    # Generate a unique token for password reset
                    token =  str(uuid.uuid4())
                    user.update_reset_password_token(token)

                    # Construct the password reset URL
                    reset_url = settings.FORGOT_PASSWORD["RESET_URL"].format(token)

                    # Remove UUID from username before returning
                    username = user.username
                    if "_" in username:
                        username = username.rsplit("_", 1)[0]

                    # Render the email message from a template
                    message = render_to_string(
                        "messenger/reset_password_link_email.html",
                        {"link": reset_url, "username": username}
                            )

                    # call send email module
                    subject = settings.FORGOT_PASSWORD["EMAIL_SUBJECT"]
                    execute_email = self.EMAIL_SERVICE.send_email(
                        email=user.email,
                        subject=subject,
                        message=message
                    )
                    if not execute_email:
                        return Response({
                            'error': f'Unable to sent email to the user: `{user.email}`',
                        }, status=status.HTTP_400_BAD_REQUEST)

                else:
                    return Response({
                        'error': 'User not found',
                        'message': 'No user found with the provided email.'
                    }, status=status.HTTP_404_NOT_FOUND)

            else:
                # Return an error if email is not provided
                return Response({
                    'error': 'Missing email: Please provide an email address to reset the password.'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Confirm that the password reset email was sent
            return Response(
                    "Password recovery email sent", status.HTTP_202_ACCEPTED
                )
        except Exception as e:
            return Response({
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def put(self, request):
        """
        Handles PUT request to update a user's password using a reset token.
        """
        token = request.data.get('token')
        new_password = request.data.get('new_password')
        confirm_password = request.data.get('confirm_password')
        try:
            user = User.objects.filter(reset_password_token=token).first()
            logger.info(f"{user} user to change password!")

            if not user.has_reset_password_token_expired:

                if user.check_password(new_password):
                    return Response(
                        "New password must be different from the old password",
                        status.HTTP_400_BAD_REQUEST
                    )

                if new_password != confirm_password:
                    return Response(
                        "New password and confirm new password does not match.",
                        status.HTTP_400_BAD_REQUEST
                    )

                if not user.is_active:
                    return Response("User not found", status.HTTP_401_UNAUTHORIZED)

                user.set_password(new_password)
                user.save()
                return Response(data={
                            'message': 'Password reset successfully'
                        }, status=status.HTTP_200_OK)
            else:
                return Response(data={
                            'error': 'Expired token: The password reset token has expired. Please request a new token.'
                        }, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            return Response(data={
                'error': f'Internal Server Error: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
