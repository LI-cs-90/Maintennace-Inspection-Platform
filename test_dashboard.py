import django
import os

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import InspectionTask
from django.utils import timezone

# Get current time
current_time = timezone.now()
today = current_time.date()

print(f"Current time: {current_time}")
print(f"Today: {today}")

# Test the old filtering method
start_of_day = current_time.replace(hour=0, minute=0, second=0, microsecond=0)
end_of_day = current_time.replace(hour=23, minute=59, second=59, microsecond=999999)
old_tasks = InspectionTask.objects.filter(scheduled_time__gte=start_of_day, scheduled_time__lte=end_of_day)
print(f"\nOld method tasks count: {old_tasks.count()}")
for task in old_tasks:
    print(f"  Task: {task.title}, Scheduled: {task.scheduled_time}, Status: {task.status}")

# Test the new filtering method
new_tasks = InspectionTask.objects.filter(scheduled_time__date=today)
print(f"\nNew method tasks count: {new_tasks.count()}")
for task in new_tasks:
    print(f"  Task: {task.title}, Scheduled: {task.scheduled_time}, Status: {task.status}")

# Test recent tasks logic
recent_tasks = new_tasks.order_by('-scheduled_time')[:10]
print(f"\nRecent tasks count: {recent_tasks.count()}")
for task in recent_tasks:
    print(f"  Task: {task.title}, Scheduled: {task.scheduled_time}, Status: {task.status}")