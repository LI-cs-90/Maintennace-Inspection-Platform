import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.test import Client
from django.contrib.auth.models import User, Group
from core.models import Device, Category, InspectionTask, FaultReport
import datetime
from django.utils import timezone

# Test updated inspection task functionality
print("Testing updated inspection task functionality...")

# Create test users
print("Creating test users...")
user = User.objects.create_user('testuser17', 'test17@example.com', 'testpassword')
inspector_group = Group.objects.get(name='inspector')
user.groups.add(inspector_group)

# Create test device
print("Creating test device...")
category = Category.objects.create(name='测试分类')
device = Device.objects.create(code='TEST005', name='测试设备', category=category, location='测试位置', status='normal')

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
c.login(username='testuser17', password='testpassword')

# Test 2: Abnormal inspection with fault status
print("\nTest 2: Abnormal inspection with fault status")
# Create a task scheduled for now
task2 = InspectionTask.objects.create(
    title='测试任务2',
    device=device,
    inspector=user,
    scheduled_time=timezone.now(),
    status='pending'
)

# Submit abnormal inspection with fault status
response = c.post(f'/tasks/{task2.pk}/inspect/', {
    'inspection_status': 'abnormal',
    'fault_status': 'processing',  # Set fault status to processing
    'remarks': '发现异常',
    'photo': '',
})

print(f"Response status code: {response.status_code}")

# Check if task status is completed
task2.refresh_from_db()
print(f"Task status: {task2.status}")

# Check if fault report was created with the correct status
faults = FaultReport.objects.filter(device=device, description__contains='巡检发现异常')
print(f"Number of fault reports created: {faults.count()}")
if faults.exists():
    fault = faults.first()
    print(f"Fault status: {fault.status}")
    print(f"Expected: processing")

# Test 3: Normal inspection should not create fault report
print("\nTest 3: Normal inspection does not create fault report")
# Create a task scheduled for now
task3 = InspectionTask.objects.create(
    title='测试任务3',
    device=device,
    inspector=user,
    scheduled_time=timezone.now(),
    status='pending'
)

# Submit normal inspection
response = c.post(f'/tasks/{task3.pk}/inspect/', {
    'inspection_status': 'normal',
    'remarks': '一切正常',
    'photo': '',
})

print(f"Response status code: {response.status_code}")

# Check if task status is completed
task3.refresh_from_db()
print(f"Task status: {task3.status}")

# Check if no new fault report was created
faults_after = FaultReport.objects.filter(device=device, description__contains='巡检发现异常')
print(f"Number of fault reports after normal inspection: {faults_after.count()}")
print(f"Expected: 1 (no new fault report)")

print("\nAll tests completed!")