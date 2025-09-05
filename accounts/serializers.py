from django.contrib.auth.models import User
from rest_framework import serializers
from django.db.models import Max
from catalog.models import GBUser, UserProfile
from .models import UserGBLink

class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(min_length=3, max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(min_length=6, write_only=True)

    def validate_username(self, v):
        if User.objects.filter(username__iexact=v).exists():
            raise serializers.ValidationError("Username already taken.")
        return v

    def validate_email(self, v):
        if User.objects.filter(email__iexact=v).exists():
            raise serializers.ValidationError("Email already in use.")
        return v

    def create(self, validated_data):
        # 1) Django auth user
        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
        )

        # 2) Allocate a fresh GBUser id after all dataset users
        max_id = GBUser.objects.aggregate(m=Max("id"))["m"] or 0
        gb = GBUser.objects.create(id=max_id + 1)

        # 3) Default profile row for sliders (optional)
        UserProfile.objects.get_or_create(user=gb)

        # 4) Link Django user <-> GBUser
        UserGBLink.objects.create(user=user, gbuser=gb)

        return {
            "user_id": user.id,
            "username": user.username,
            "email": user.email,
            "gb_user_id": gb.id,
        }
