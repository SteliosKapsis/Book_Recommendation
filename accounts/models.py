from django.db import models
from django.contrib.auth.models import User
from catalog.models import GBUser

class UserGBLink(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="gb_link")
    gbuser = models.OneToOneField(GBUser, on_delete=models.CASCADE, related_name="auth_link")

    def __str__(self):
        return f"{self.user.username} -> GBUser({self.gbuser_id})"
