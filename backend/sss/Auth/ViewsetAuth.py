import sys
from rest_framework import status, viewsets
from rest_framework.response import Response
from django.db import IntegrityError
from rest_framework.decorators import action,permission_classes
from rest_framework.permissions import IsAuthenticated
from django.core.mail import send_mail
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from django.core.exceptions import ObjectDoesNotExist
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from .models import CustomUser,EmailOTP, PasswordResetToken
from .serializers import CustomUserSerializer, ListUserSerializer,PasswordResetRequestSerializer,PasswordResetConfirmSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from .utils import decrypt_text, send_otp_email, sendResetEmail

import random
# from rest_framework_simplejwt.authentication import JWTAuthentication
# from .permissions import IsSuperAdmin

class UserViewSet(viewsets.ModelViewSet):
    queryset = CustomUser.objects.all()
    serializer_class = CustomUserSerializer
   
    def createJWTTokens(self, user):
        refresh = RefreshToken.for_user(user)
        return {
            'refresh': str(refresh),
            'access': str(refresh.access_token),
        }

    @action(detail=False, methods=['post'])
    def signup(self, request):
        try:
            email = request.data.get('email')
            password = request.data.get('password')
            # email = decrypt_text(request.data.get('email'))
            # password = decrypt_text(request.data.get('password'))
            role = request.data.get('role')
            phone = request.data.get('phone')
            firstName = request.data.get('firstName')
            lastName = request.data.get('lastName')
            companyName = request.data.get('companyName')
            address = request.data.get('address')
            about = request.data.get('about', '')

            if User.objects.filter(username=email).exists():
                return Response({'error': f'User with email "{email}" already exists'}, status=status.HTTP_409_CONFLICT)

            with transaction.atomic():  # Ensure atomicity
                user = User.objects.create_user(username=email, email=email, password=password)
                
                custom_user = CustomUser.objects.create(user=user,  firstName=firstName, lastName=lastName,
                    companyName=companyName, phone=phone, address=address, about=about, role=role
                )
                otp_code = str(random.randint(100000, 999999))
                expires_at = timezone.now() + timedelta(minutes=10)
                EmailOTP.objects.create(user=custom_user, code=otp_code, expires_at=expires_at)
                email_sent = send_otp_email(email, otp_code)
            if not email_sent:
                raise Exception("Failed to send OTP email")
            # Success response after transaction commits
            return Response({
                'message': 'User created successfully, OTP is sent to your email',
                'user': CustomUserSerializer(custom_user).data
            }, status=status.HTTP_201_CREATED)
        except IntegrityError:
            print('Error on line {}'.format(sys.exc_info()[-1].tb_lineno))
            return Response({'error': 'Database integrity error occurred'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        except Exception as e:
            return Response({'error': f'An unexpected error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def login(self, request):
        username = request.data.get('email')  # frontend sends email, but it's stored as username
        password = request.data.get('password')
        if not username or not password:
            return Response({'error': 'Username and password are required'}, status=status.HTTP_400_BAD_REQUEST)
        #try:
           # username = decrypt_text(username)
           # password = decrypt_text(password)
        #except ValueError as e:
           # return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(username=username)
            custom_user = CustomUser.objects.get(user=user)
            if not custom_user.isApproved:
                return Response({'error': 'Your ID is not approved. Contact admin'}, status=status.HTTP_400_BAD_REQUEST)
        except (User.DoesNotExist, CustomUser.DoesNotExist):
            return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)
        user = authenticate(username=username, password=password)
        if user is not None:
            tokens = self.createJWTTokens(user)
            response = Response({
                'message': 'Login successful',
                'user': CustomUserSerializer(custom_user).data
            }, status=status.HTTP_200_OK)
            response.set_cookie('access_token', tokens['access'], httponly=True, secure=False, samesite='Lax')
            response.set_cookie('refresh_token', tokens['refresh'], httponly=True, secure=False, samesite='Lax')
            return response
        else:
            return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

    @action(detail=True, methods=['patch'])
    def updateUser(self, request, pk=None):
        try:
            user = CustomUser.objects.get(pk=pk)
        except ObjectDoesNotExist:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
        serializer = self.get_serializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['delete'])
    def deleteUser(self, request, pk=None):
        try:
            user = CustomUser.objects.get(pk=pk)
            user.delete()
            return Response({'message': 'User deleted successfully'}, status=status.HTTP_204_NO_CONTENT)
        except ObjectDoesNotExist:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response(
                {"message": f"Unexpected error: {str(e)}", "status": status.HTTP_500_INTERNAL_SERVER_ERROR},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            ) 
  
    # @permission_classes([IsAuthenticated, IsSuperAdmin])
    # @permission_classes([IsAuthenticated, IsSuperAdmin])
    @action(detail=False, methods=['post'])
    def approveUser(self, request):
        try:
            isApproved = request.data.get('isApproved')
            entityKey = request.data.get('entityKey')
            if isApproved is None:
                return Response({'error': 'IsApproved parameter is required'}, status=status.HTTP_400_BAD_REQUEST)
            if entityKey is None:
                return Response({'error': 'EntityKey parameter is required'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                user = CustomUser.objects.get(pk=entityKey)
            except CustomUser.DoesNotExist:
                return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
            if user.isApproved and isApproved:
                return Response({'error': 'This user is already approved'}, status=status.HTTP_400_BAD_REQUEST)
            if user.role in ['Distributor', 'Vendor']:
                user.isApproved = isApproved
                user.isDeclined = False
                user.save()
                serialized_user = CustomUserSerializer(user).data
                return Response({
                    'message': 'Verification status updated successfully',
                    'user': {
                        'email': user.user.username,'entityKey': user.pk,'role': user.role, 'isApproved': user.isApproved,'isDeclined': user.isDeclined
                    }
                }, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'User role is not authorized for verification'}, status=status.HTTP_403_FORBIDDEN)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
          
    @action(detail=False, methods=['post'])
    # @permission_classes([IsAuthenticated, IsSuperAdmin])
    def activeUser(self, request):
        try:
            isActive = request.data.get('isActive')
            entityKey = request.data.get('entityKey')
            if isActive is None:
                return Response({'error': 'IsActive parameter is required'}, status=status.HTTP_400_BAD_REQUEST)
            if entityKey is None:
                return Response({'error': 'EntityKey parameter is required'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                user = CustomUser.objects.get(pk=entityKey)
            except CustomUser.DoesNotExist:
                return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
            if user.isActive and isActive:
                return Response({'error': 'This user is already active'}, status=status.HTTP_400_BAD_REQUEST)
            if user.role in ['Distributor', 'Vendor']:
                user.isActive = isActive
                user.save()
                return Response({'message': 'IsActive status updated successfully'}, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'User role is not authorized for activation'}, status=status.HTTP_403_FORBIDDEN)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
           
    @action(detail=False, methods=['post'])
    def listUsers(self, request):
        try:
            filters = {}
            role = request.data.get('role', None)
            if role:
                filters['role'] = role
            isApproved = request.data.get('isApproved', None)
            if isApproved is not None:
                filters['isApproved'] = isApproved
            users = CustomUser.objects.filter(**filters)
            if not users.exists():
              return Response({'message': 'Users not found'}, status=status.HTTP_404_NOT_FOUND)
            serializer = ListUserSerializer(users, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)       
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        
    @action(detail=False, methods=['post'])
    def declineUser(self, request):
        try:
            entityKey = request.data.get('entityKey', None)
            isDeclined = request.data.get('isDeclined', None) 
            if isDeclined is None:
                return Response({'error': 'isDeclined parameter is required'}, status=status.HTTP_400_BAD_REQUEST) 
            if entityKey is None:
                return Response({'error': 'entityKey parameter is required'}, status=status.HTTP_400_BAD_REQUEST)                   
            try:
                user = CustomUser.objects.get(entityKey=entityKey)
            except user.DoesNotExist:
                return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
            
            if user.isDeclined and isDeclined:
               return Response({'error': 'This user is already declined '}, status=status.HTTP_400_BAD_REQUEST)        
            if isDeclined:
                user.isApproved = False
                user.isDeclined = isDeclined 
                user.save()
                return Response({'message': 'User declined status updated successfully'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
             
    @action(detail=False, methods=['post'])
    def createSecondaryRole(self, request):
        email = request.data.get("email")
        secondaryRole = request.data.get("secondaryRole")   
        if not email:
            return Response({"error": "Email is required"}, status=status.HTTP_400_BAD_REQUEST)
        if not secondaryRole:
            return Response({"error": "Secondary role is required"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = CustomUser.objects.get(user__username=email) 
        except CustomUser.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)

        valid_roles = ['Distributor', 'Vendor']
        if secondaryRole not in valid_roles:
            return Response({"error": "Invalid secondary role"}, status=status.HTTP_400_BAD_REQUEST)

        if user.role == secondaryRole:
            return Response({"error": "Secondary role cannot be the same as the primary role"}, status=status.HTTP_400_BAD_REQUEST)

        user.secondaryRole = secondaryRole
        user.isMultiRole = True
        user.save()

        return Response({
            "message": "Secondary role assigned successfully",
            "user": {
                "email": user.user.username, "primaryRole": user.role, "secondaryRole": user.secondaryRole, "isMultiplyRole": user.isMultiRole
            }
        }, status=status.HTTP_200_OK)
    
    
    @action(detail=False, methods=['post'])
    def approveMultiRoleUser(self, request):
        try:
            isApproved = request.data.get('isMultiRoleApproved')
            entityKey = request.data.get('entityKey')
            if isApproved is None:
                return Response({'error': 'isMultiRoleApproved parameter is required'}, status=status.HTTP_400_BAD_REQUEST)
            if entityKey is None:
                return Response({'error': 'EntityKey parameter is required'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                user = CustomUser.objects.get(pk=entityKey)
            except CustomUser.DoesNotExist:
                return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
            if not user.isMultiRole:
                return Response({'error': 'User does not have multiple roles'}, status=status.HTTP_400_BAD_REQUEST)
            if user.isMultiRoleApproved and isApproved:
                return Response({'error': 'This user’s second role is already approved'}, status=status.HTTP_400_BAD_REQUEST)
            user.isMultiRoleApproved = isApproved
            user.save()

            return Response({
                'message': 'MultiRole approval updated successfully',
                'user': {
                    'email': user.user.username, 'entityKey': user.pk, 'secondaryRole': user.secondaryRole,'isMultiplyRole': user.isMultiRole,
                    'isMultiRoleApproved': user.isMultiRoleApproved
                }
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['post'])
    def multiRoleLogin(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        selected_role = request.data.get('role')  # Role user wants to log in with 
        authenticated_user = False
        if not email or not password:
            return Response({'error': 'Email and password are required'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            email = decrypt_text(email)
            password = decrypt_text(password)
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = CustomUser.objects.get(user__email=email)
            if not user.isMultiRole:
                return Response({'error': 'This user is not authorized for multi-role login.'}, status=status.HTTP_403_FORBIDDEN)
            if not user.isMultiRoleApproved:
                return Response({'error': 'Multi-role access not approved. Contact admin.'}, status=status.HTTP_403_FORBIDDEN)
            if not user.user.check_password(password):
                return Response({'error': 'Invalid credentials.'}, status=status.HTTP_401_UNAUTHORIZED)

            if not selected_role:
                roles = list(filter(None, [user.role, user.secondaryRole]))
                return Response({
                    'message': 'Multi-role user. Please select a role to log in.',
                    'available_roles': roles
                }, status=status.HTTP_200_OK)

            if selected_role in [user.role, user.secondaryRole]:
                authenticated_user = authenticate(username=email, password=password)
            else:
                return Response({'error': 'Invalid role selected.'}, status=status.HTTP_400_BAD_REQUEST)

            if authenticated_user:
                tokens = self.createJWTTokens(authenticated_user)
                response = Response({
                    'message': f'Login successful with role: {selected_role}',
                    'user': {
                        'entityKey': user.pk, 'email': authenticated_user.username,'role': selected_role,
                        'isMultiRole': user.isMultiRole, 'isMultiRoleApproved': user.isMultiRoleApproved
                    }
                }, status=status.HTTP_200_OK)
                response.set_cookie('access_token', tokens['access'], httponly=True, secure=False, samesite='Lax')
                response.set_cookie('refresh_token', tokens['refresh'], httponly=True, secure=False, samesite='Lax')
                return response
            else:
                return Response({'error': 'Authentication failed.'}, status=status.HTTP_401_UNAUTHORIZED)
        except CustomUser.DoesNotExist:
            return Response({'error': 'User not found.'}, status=status.HTTP_404_NOT_FOUND)
            
    @action(detail=False, methods=['post'])
    def verifyOtp(self, request):
        try:
            email = request.data.get('email')
            otp = request.data.get('otp')
            user = CustomUser.objects.get(user__email=email)
            otp_obj = EmailOTP.objects.filter(user=user, code=otp).last()

            if not otp_obj:
                return Response({'error': 'Invalid OTP'}, status=status.HTTP_400_BAD_REQUEST)

            if otp_obj.is_expired():
                return Response({'error': 'OTP expired'}, status=status.HTTP_400_BAD_REQUEST)
            user.isVerified = True
            user.save()

            return Response({
                "message": "User verified successfully! Your profile has been submitted to the SuperAdmin for approval."
            }, status=status.HTTP_200_OK)

        except CustomUser.DoesNotExist:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)

        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
 
    # forgot password
    @action(detail=False, methods=['post'])
    def forgot_password(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            try:
                user = CustomUser.objects.get(user__email=email)
            except CustomUser.DoesNotExist:
                 return Response({'error': 'User does not exist'}, status=status.HTTP_404_NOT_FOUND)
            token = PasswordResetToken.generate_token()
            expires_at = timezone.now() + timezone.timedelta(hours=1)

            PasswordResetToken.objects.create(
                user=user,
                token=token,
                expires_at=expires_at
            )

            reset_link = f"{settings.FRONTEND_URL}/reset-password/{token}/"

            # Use custom SMTP email sender
            email_sent = sendResetEmail(email, reset_link)

            if email_sent:
                return Response({'message': 'This email is registered, a password reset link has been sent.','token': token}, status=status.HTTP_200_OK)
            else:
                return Response({'error': 'Failed to send reset email. Please try again.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def reset_password(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if serializer.is_valid():
            token = serializer.validated_data['token']
            new_password = serializer.validated_data['new_password']

            try:
                reset_token = PasswordResetToken.objects.get(token=token)
            except PasswordResetToken.DoesNotExist:
                return Response({'error': 'Invalid or expired token'}, status=status.HTTP_400_BAD_REQUEST)

            if reset_token.is_expired():
                reset_token.delete()  # Clean up expired tokens
                return Response({'error': 'Token expired'}, status=status.HTTP_400_BAD_REQUEST)

            user = reset_token.user.user
            user.set_password(new_password)
            user.save()

            reset_token.delete()  # Invalidate token

            return Response({'message': 'Password successfully reset.'}, status=status.HTTP_200_OK)        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

