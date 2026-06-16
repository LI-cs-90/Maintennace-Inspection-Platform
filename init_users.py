import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth.models import User, Group
from core.models import Profile

def create_groups():
    group_names = ['superadmin', 'admin', 'inspector', 'guest']
    for name in group_names:
        group, created = Group.objects.get_or_create(name=name)
        if created:
            print(f"Created group: {name}")
        else:
            print(f"Group already exists: {name}")
    print("All groups created successfully!")

def create_users():
    create_groups()
    
    # Super Admin - 系统超级管理员，拥有完全权限
    superadmin_group = Group.objects.get(name='superadmin')
    if not User.objects.filter(username='superadmin').exists():
        superadmin = User.objects.create_superuser('superadmin', 'superadmin@example.com', 'super123')
        superadmin.groups.add(superadmin_group)
        print("Superuser superadmin created and added to superadmin group.")
    else:
        superadmin = User.objects.get(username='superadmin')
        if superadmin_group not in superadmin.groups.all():
            superadmin.groups.add(superadmin_group)
            print("Superuser superadmin added to superadmin group.")

    # Admin - 班组长，可以分配inspector和guest权限
    admin_group = Group.objects.get(name='admin')
    if not User.objects.filter(username='admin').exists():
        admin = User.objects.create_user('admin', 'admin@example.com', 'admin123')
        admin.groups.add(admin_group)
        print("User admin created and added to admin group.")
    else:
        admin = User.objects.get(username='admin')
        if admin_group not in admin.groups.all():
            admin.groups.add(admin_group)
            print("User admin added to admin group.")

    # Inspector - 巡检员，可以执行巡检和上报故障
    inspector_group = Group.objects.get(name='inspector')
    if not User.objects.filter(username='inspector').exists():
        inspector = User.objects.create_user('inspector', 'inspector@example.com', 'insp123')
        inspector.groups.add(inspector_group)
        print("User inspector created and added to inspector group.")
    else:
        inspector = User.objects.get(username='inspector')
        if inspector_group not in inspector.groups.all():
            inspector.groups.add(inspector_group)
            print("User inspector added to inspector group.")

    # Guest - 访客，只能查看
    guest_group = Group.objects.get(name='guest')
    if not User.objects.filter(username='guest').exists():
        guest = User.objects.create_user('guest', 'guest@example.com', 'guest123')
        guest.groups.add(guest_group)
        print("User guest created and added to guest group.")
    else:
        guest = User.objects.get(username='guest')
        if guest_group not in guest.groups.all():
            guest.groups.add(guest_group)
            print("User guest added to guest group.")

if __name__ == '__main__':
    create_users()
