import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth.models import User, Group

# Get all users
users = User.objects.all()

updated_count = 0

for user in users:
    # Check user groups
    is_superadmin = user.groups.filter(name='superadmin').exists()
    is_admin = user.groups.filter(name='admin').exists()
    
    # Determine new permissions
    new_is_staff = is_superadmin or is_admin
    new_is_superuser = is_superadmin
    
    # Update if needed
    if user.is_staff != new_is_staff or user.is_superuser != new_is_superuser:
        user.is_staff = new_is_staff
        user.is_superuser = new_is_superuser
        user.save()
        updated_count += 1
        print(f"Updated user {user.username}: is_staff={new_is_staff}, is_superuser={new_is_superuser}")

print(f"\nTotal users updated: {updated_count}")