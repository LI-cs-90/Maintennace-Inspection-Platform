import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.test import Client
from django.contrib.auth.models import User, Group
from core.models import Device, Category, FaultReport
import datetime

# Test fault reporting via QR code
print("Testing fault reporting via QR code...")

# Create test user and device
user = User.objects.create_user('testuser15', 'test15@example.com', 'testpassword')
admin_group = Group.objects.get(name='admin')
user.groups.add(admin_group)

category = Category.objects.create(name='测试分类')
device = Device.objects.create(code='TEST003', name='测试设备', category=category, location='测试位置', status='normal')

print(f"Initial device status: {device.status}")
print(f"Device status should be 'normal' initially")

# Create client and login
c = Client()
c.login(username='testuser15', password='testpassword')

# Test fault reporting via QR code URL
response = c.post('/devices/TEST003/fault_report/', {
    'level': 'important',
    'description': '测试故障描述',
    'photo': '',
})

print(f"Response status code: {response.status_code}")

# Refresh device object from database
device.refresh_from_db()
print(f"Device status after fault report: {device.status}")
print(f"Device status should be 'abnormal' now")

# Check if fault report was created
faults = FaultReport.objects.filter(device=device)
print(f"Number of fault reports: {faults.count()}")
if faults.exists():
    fault = faults.first()
    print(f"Fault report status: {fault.status}")

# Test fault resolution
if faults.exists():
    fault = faults.first()
    response = c.post(f'/faults/{fault.pk}/resolve/', {
        'repair_notes': '测试维修备注',
        'status': 'resolved',
    })
    print(f"Resolution response status code: {response.status_code}")
    
    # Refresh device object from database
device.refresh_from_db()
print(f"Device status after fault resolution: {device.status}")
print(f"Device status should be 'normal' now")

print("Test completed!")