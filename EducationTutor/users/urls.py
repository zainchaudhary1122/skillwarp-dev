from django.urls import path
from .views import *

urlpatterns = [
    path("create-user/", CreateUserAPIView.as_view(), name="create-user"),
    path('login/', LoginUserAPIView.as_view(), name='login'),
    path('reset-password/', ResetPasswordAPIView.as_view(), name='reset_password'),
    # path('social/', SocialUser.as_view(), name='social_auth'),

]