from django.contrib.auth.models import User
from Auth.models import CustomUser

def createSuperadmin():
    email = "superadmin@sss.com"
    password = "Pass@1234"
    
    if not CustomUser.objects.filter(user__email=email).exists():
        user = User.objects.create_superuser(
            username=email,
            email=email,
            password=password
        )
        
        custom_user = CustomUser.objects.create(
            user=user,
            firstName="Super",
            lastName="Admin",
            role="SuperAdmin",
            isApproved=True,
            isActive=True,
            companyName="AdminCorp"
        )
        
        print(f"SuperAdmin created successfully! Email: {email}, Password: {password}")
    else:
        print("SuperAdmin already exists!")

# Call the function
createSuperadmin()
