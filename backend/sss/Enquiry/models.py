
from django.db import models
import uuid


class Enquiry(models.Model):
    entityKey = models.UUIDField(primary_key=True, editable=False, default=uuid.uuid4)
    email = models.EmailField(max_length=255, unique=True,blank=True, null=True)
    fullName = models.CharField(max_length=100,blank=True, null=True)
    contact = models.CharField(max_length=15,blank=True, null=True)  # Modify the max_length as needed
    address = models.TextField(blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    companyName = models.CharField(max_length=100, blank=True, null=True)
    added_on = models.DateTimeField(auto_now_add=True,blank=True, null=True)
    image = models.ImageField(upload_to='enquiryImages/', null=True, blank=True)
    imageDetails = models.JSONField(blank=True, null=True)

    def __str__(self):
        return self.entity_key
