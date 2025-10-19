from django.urls import path
from catalog.recomendation_views import recommend
from catalog.onboarding_views import onboard_options, onboard_submit, onboarding_status, onboarding_choices 
from accounts.views import register, me
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView


urlpatterns = [
    path("api/onboard/options", onboard_options),
    path("api/onboard/submit",  onboard_submit),
    path("api/recommend",       recommend),
    path("api/auth/register", register),
    path("api/auth/token", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/auth/token/refresh", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/me", me),
    path("api/onboarding/status", onboarding_status),
    path('api/onboarding/choices', onboarding_choices, name='onboarding_choices'),

]
