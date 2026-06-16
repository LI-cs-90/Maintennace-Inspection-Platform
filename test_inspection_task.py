import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.test import Client
from django.contrib.auth.models import User, Group
from core.models import Device, Category, InspectionTask, FaultReport
import datetime
from django.utils import timezone

# Test inspection task functionality
print("Testing inspection task functionality...")

# Create test users
print("Creating test users...")
user = User.objects.create_user('testuser16', 'test16@example.com', 'testpassword')
inspector_group = Group.objects.get(name='inspector')
user.groups.add(inspector_group)

admin_user = User.objects.create_user('adminuser', 'admin@example.com', 'adminpassword')
admin_group = Group.objects.get(name='admin')
admin_user.groups.add(admin_group)

# Create test device
print("Creating test device...")
category = Category.objects.create(name='测试分类')
device = Device.objects.create(code='TEST004', name='测试设备', category=category, location='测试位置', status='normal')

# Test 1: Time check - inspector cannot complete task before scheduled time
print("\nTest 1: Time check for inspector")
# Create a task scheduled for tomorrow
tomorrow = timezone.now() + datetime.timedelta(days=1)
task = InspectionTask.objects.create(
    title='测试任务',
    device=device,
    inspector=user,
    scheduled_time=tomorrow,
    status='pending'
)

# Create client and login as inspector
c = Client()
c.login(username='testuser16', password='testpassword')

# Try to complete the task
response = c.post(f'/tasks/{task.pk}/inspect/', {
    'inspection_status': 'normal',
    'remarks': '测试备注',
    'photo': '',
})

print(f"Response status code: {response.status_code}")
print(f"Response URL: {response.url}")

# Check if task status is still pending
task.refresh_from_db()
print(f"Task status after attempt: {task.status}")
print(f"Expected: pending (inspector should not be able to complete early)")

# Test 2: Time check - admin can complete task before scheduled time
print("\nTest 2: Time check for admin")
# Create a new task scheduled for tomorrow
task2 = InspectionTask.objects.create(
    title='测试任务2',
    device=device,
    inspector=user,
    scheduled_time=tomorrow,
    status='pending'
)

# Login as admin
c.login(username='adminuser', password='adminpassword')

# Try to complete the task
response = c.post(f'/tasks/{task2.pk}/inspect/', {
    'inspection_status': 'normal',
    'remarks': '测试备注',
    'photo': '',
})

print(f"Response status code: {response.status_code}")
print(f"Response URL: {response.url}")

# Check if task status is completed
task2.refresh_from_db()
print(f"Task status after attempt: {task2.status}")
print(f"Expected: completed (admin should be able to complete early)")

# Test 3: Abnormal inspection should create fault report
print("\nTest 3: Abnormal inspection creates fault report")
# Create a task scheduled for now
task3 = InspectionTask.objects.create(
    title='测试任务3',
    device=device,
    inspector=user,
    scheduled_time=timezone.now(),
    status='pending'
)

# Login as inspector
c.login(username='testuser16', password='testpassword')

# Submit abnormal inspection
response = c.post(f'/tasks/{task3.pk}/inspect/', {
    'inspection_status': 'abnormal',
    'remarks': '发现异常',
    'photo': '',
})

print(f"Response status code: {response.status_code}")

# Check if task status is completed
task3.refresh_from_db()
print(f"Task status: {task3.status}")

# Check if fault report was created
faults = FaultReport.objects.filter(device=device, description__contains='巡检发现异常')
print(f"Number of fault reports created: {faults.count()}")
print(f"Expected: 1")

# Check if device status is abnormal
device.refresh_from_db()
print(f"Device status: {device.status}")
print(f"Expected: abnormal")

# Test 4: Normal inspection should not create fault report
print("\nTest 4: Normal inspection does not create fault report")
# Create a task scheduled for now
task4 = InspectionTask.objects.create(
    title='测试任务4',
    device=device,
    inspector=user,
    scheduled_time=timezone.now(),
    status='pending'
)

# Submit normal inspection
response = c.post(f'/tasks/{task4.pk}/inspect/', {
    'inspection_status': 'normal',
    'remarks': '一切正常',
    'photo': '',
})

print(f"Response status code: {response.status_code}")

# Check if task status is completed
task4.refresh_from_db()
print(f"Task status: {task4.status}")

# Check if no new fault report was created
faults_after = FaultReport.objects.filter(device=device, description__contains='巡检发现异常')
print(f"Number of fault reports after normal inspection: {faults_after.count()}")
print(f"Expected: 1 (no new fault report)")

print("\nAll tests completed!")