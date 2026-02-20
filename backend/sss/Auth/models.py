import uuid
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.conf import settings 
from django.db import models
from django.utils import timezone
import random
import string


# Create your models here.
from django.db import models
from django.contrib.auth.models import User
import uuid

class CustomUser(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='custom_user')
    entityKey = models.UUIDField(primary_key=True, editable=False, default=uuid.uuid4)
    firstName = models.CharField(max_length=15,blank=True, null=True)
    lastName = models.CharField(max_length=15,blank=True, null=True)
    companyName = models.CharField(max_length=255,blank=True, null=True)
    phone = models.CharField(max_length=13,blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    about = models.CharField(max_length=255, blank=True, null=True)
    
    isActive = models.BooleanField(default=False)
    isApproved = models.BooleanField(default=False)
    isMultiRoleApproved = models.BooleanField(default=False)
    role = models.CharField(max_length=50, choices=[('Distributor', 'Distributor'), ('Vendor', 'Vendor'), ('SuperAdmin', 'SuperAdmin')])
    secondaryRole = models.CharField(max_length=20, choices=[('Distributor', 'Distributor'), ('Vendor', 'Vendor')], null=True, blank=True)
    isMultiRole = models.BooleanField(default=False)
    isVerified = models.BooleanField(default=False)
    isDeclined = models.BooleanField(default=False)


    def __str__(self):
        return self.user.username


class EmailOTP(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    def is_expired(self):
        return timezone.now() > self.expires_at
    
    def __str__(self):
        return f"OTP for {self.user.email} - Code: {self.code} (Expires at {self.expires_at})"


class PasswordResetToken(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    token = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    def is_expired(self):
        return timezone.now() > self.expires_at

    @staticmethod
    def generate_token():
        return str(uuid.uuid4())