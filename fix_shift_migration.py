import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import InspectionTask, Shift

# Get shift objects
try:
    morning_shift = Shift.objects.get(code='morning')
    noon_shift = Shift.objects.get(code='noon')
    night_shift = Shift.objects.get(code='night')
    
    # Update tasks with old string values to new foreign key values
    updated_count = 0
    
    # Get all tasks and check their shift values
    all_tasks = InspectionTask.objects.all()
    for task in all_tasks:
        if hasattr(task, 'shift'):
            shift_value = task.shift
            if isinstance(shift_value, str):
                # This is an old string value, update to foreign key
                if shift_value == 'morning':
                    task.shift = morning_shift
                    task.save()
                    updated_count += 1
                elif shift_value == 'noon':
                    task.shift = noon_shift
                    task.save()
                    updated_count += 1
                elif shift_value == 'night':
                    task.shift = night_shift
                    task.save()
                    updated_count += 1
    
    print(f'成功更新了 {updated_count} 个任务的班次关联')
    
except Exception as e:
    print(f'更新过程中出现错误: {e}')