import django
import os

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import InspectionTask
from django.utils import timezone

# Get current time
current_time = timezone.now()
print(f"Current time: {current_time}")
print(f"Current date: {current_time.date()}")

# Get all tasks
tasks = InspectionTask.objects.all()
print(f"Total tasks: {tasks.count()}")

# Print task details
for task in tasks:
    print(f"Task: {task.title}")
    print(f"  Scheduled time: {task.scheduled_time}")
    print(f"  Scheduled date: {task.scheduled_time.date()}")
    print(f"  Status: {task.status}")
    print(f"  Is today: {task.scheduled_time.date() == current_time.date()}")
    print()