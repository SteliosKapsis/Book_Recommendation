from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from .serializers import RegisterSerializer

@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    ser = RegisterSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    data = ser.save()
    return Response({"ok": True, **data}, status=status.HTTP_201_CREATED)

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    user = request.user
    link = getattr(user, "gb_link", None)
    return Response({
        "user_id": user.id,
        "username": user.username,
        "email": user.email,
        "gb_user_id": link.gbuser.id if link else None,
    })
