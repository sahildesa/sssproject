from rest_framework import serializers
from .models import CustomUser
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import PasswordResetToken
class CustomUserSerializer(serializers.ModelSerializer):
    email = serializers.CharField(source='user.username')
    password = serializers.CharField(write_only=True, source='user.password')

    class Meta:
        model = CustomUser
        fields = [
            'entityKey',
            'email',
            'password',
            'role',
            'phone',
            'firstName',
            'lastName',
            'companyName',
            'about',
            'address',
        ]
        extra_kwargs = {
            'password': {'write_only': True}
        }

    def create(self, validated_data):
        user_data = validated_data.pop('user')
        password = user_data.pop('password')
        username = user_data.pop('username')

        user = User.objects.create_user(username=username, email=username)
        user.set_password(password)
        user.save()

        custom_user = CustomUser.objects.create(user=user, **validated_data)
        return custom_user

    def update(self, instance, validated_data):
        user_data = validated_data.pop('user', {})
        username = user_data.get('username')
        password = user_data.get('password')

        # Update user fields
        if username:
            instance.user.username = username
            instance.user.email = username
        if password:
            instance.user.set_password(password)
        instance.user.save()

        # Update CustomUser fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        return instance

    
class ListUserSerializer(serializers.ModelSerializer):
    email = serializers.CharField(source='user.username')  # ✅ pulls from default User model       # Optional, if email is needed
    class Meta:
        model = CustomUser
        fields = ['entityKey', 'email', 'about', 'isApproved', 'role']

#Forgot password
class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=255)
    new_password = serializers.CharField(min_length=8, write_only=True)