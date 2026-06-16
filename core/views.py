from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, DetailView, CreateView, UpdateView, TemplateView, View, FormView, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.utils import timezone
from django.db.models import Count, Q
from django.http import HttpResponse
from django import forms
from openpyxl import Workbook, load_workbook
from .models import Device, InspectionTask, InspectionRecord, FaultReport, AuditLog, Category, Shift, InspectionGroup, InspectionItem, InspectionItemResult
from django.contrib import messages
from django.contrib.auth.models import User
from .forms import InspectionPlanForm, UserCreationForm, UserChangeForm, FaultReportForm, InspectionGroupForm, InspectionItemForm
import datetime
import json

# Mixins for Role-based access control
class SuperAdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.groups.filter(name='superadmin').exists()

class AdminRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.groups.filter(name__in=['superadmin', 'admin']).exists()

class InspectorRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.groups.filter(name__in=['superadmin', 'admin', 'inspector']).exists()

class GuestRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.groups.filter(name__in=['superadmin', 'admin', 'inspector', 'guest']).exists()

# Dashboard View
class DashboardView(LoginRequiredMixin, GuestRequiredMixin, TemplateView):
    template_name = 'core/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Add user group information to context
        context['is_superadmin'] = self.request.user.groups.filter(name='superadmin').exists()
        context['is_admin'] = self.request.user.groups.filter(name='admin').exists()
        context['is_inspector'] = self.request.user.groups.filter(name='inspector').exists()
        context['is_guest'] = self.request.user.groups.filter(name='guest').exists()
        
        # Handle auto refresh interval
        refresh_interval = self.request.GET.get('refresh', '5')
        try:
            refresh_interval = int(refresh_interval)
        except ValueError:
            refresh_interval = 5
        
        # Valid refresh intervals: 0, 1, 5, 10, 30
        valid_intervals = [0, 1, 5, 10, 30]
        if refresh_interval not in valid_intervals:
            refresh_interval = 5
        
        context['refresh_interval'] = refresh_interval
        context['refresh_interval_minutes'] = refresh_interval
        
        # Update task statuses
        current_time = timezone.now()
        
        # Get local timezone
        from django.utils.timezone import get_current_timezone
        local_tz = get_current_timezone()
        
        # Convert current time to local timezone
        local_current_time = current_time.astimezone(local_tz)
        current_date = local_current_time.date()
        
        # Check pending tasks and mark as overdue if needed
        pending_tasks = InspectionTask.objects.select_related('shift').filter(status='pending')
        for task in pending_tasks:
            # Check if task has a shift and if it's a full-day shift
            is_full_day_shift = False
            if task.shift:
                # Check if shift name contains '全天' or code is 'all_day'
                if '全天' in task.shift.name or task.shift.code == 'all_day':
                    is_full_day_shift = True
            
            # For full-day shifts, check if the task date is in the past
            if is_full_day_shift:
                # Convert task scheduled time to local timezone
                local_scheduled_time = task.scheduled_time.astimezone(local_tz)
                task_date = local_scheduled_time.date()
                # For full-day shifts, mark as overdue if task date is in the past
                if task_date < current_date:
                    task.status = 'overdue'
                    task.save()
            else:
                # For regular shifts, mark as overdue if current time is after scheduled time
                if current_time > task.scheduled_time:
                    task.status = 'overdue'
                    task.save()
        
        # Check overdue tasks and reset to pending if needed (for full-day shifts)
        overdue_tasks = InspectionTask.objects.select_related('shift').filter(status='overdue')
        for task in overdue_tasks:
            # Check if task has a shift and if it's a full-day shift
            is_full_day_shift = False
            if task.shift:
                # Check if shift name contains '全天' or code is 'all_day'
                if '全天' in task.shift.name or task.shift.code == 'all_day':
                    is_full_day_shift = True
            
            # For full-day shifts, only reset to pending if task date is today or in the future
            if is_full_day_shift:
                # Convert task scheduled time to local timezone
                local_scheduled_time = task.scheduled_time.astimezone(local_tz)
                task_date = local_scheduled_time.date()
                if task_date >= current_date:
                    task.status = 'pending'
                    task.save()
        
        # Statistics
        context['total_devices'] = Device.objects.count()
        # 修改为统计故障记录中待处理和处理中的问题数量
        context['inspection_abnormal_pending'] = FaultReport.objects.filter(status__in=['pending', 'processing']).count()
        
        # Today's inspection tasks
        from django.utils.timezone import get_current_timezone
        
        # Get current time in local timezone
        local_tz = get_current_timezone()
        current_time = timezone.now()
        local_current_time = current_time.astimezone(local_tz)
        today = local_current_time.date()
        
        # Debug information
        print(f"Current time: {current_time}")
        print(f"Local current time: {local_current_time}")
        print(f"Today: {today}")
        
        # Helper method to get user-filtered tasks
        def get_user_tasks():
            qs = InspectionTask.objects.all()
            # For inspectors, show their own tasks and tasks assigned to their groups
            if self.request.user.groups.filter(name='inspector').exists():
                qs = qs.filter(Q(inspector=self.request.user) | Q(group__members=self.request.user))
            # For admins, if assigned to inspection groups, filter by groups; otherwise show all
            elif self.request.user.groups.filter(name='admin').exists():
                user_groups = self.request.user.inspection_groups.all()
                if user_groups.exists():
                    qs = qs.filter(Q(inspector=self.request.user) | Q(group__in=user_groups))
            return qs
        
        # Get user-filtered tasks and filter by today's date in local time
        all_tasks = get_user_tasks()
        tasks_today = []
        for task in all_tasks:
            # Convert task scheduled time to local timezone
            local_scheduled_time = task.scheduled_time.astimezone(local_tz)
            if local_scheduled_time.date() == today:
                tasks_today.append(task)
        
        total_tasks_today = len(tasks_today)
        print(f"Total tasks today: {total_tasks_today}")
        
        # Print task details for debugging
        for task in tasks_today:
            local_scheduled_time = task.scheduled_time.astimezone(local_tz)
            print(f"Task: {task.title}, Scheduled time (UTC): {task.scheduled_time}, Scheduled time (local): {local_scheduled_time}, Status: {task.status}")
        
        # Count completed tasks
        completed_tasks_today = sum(1 for task in tasks_today if task.status == 'completed')
        context['total_tasks_today'] = total_tasks_today
        context['today_completion_rate'] = (completed_tasks_today / total_tasks_today * 100) if total_tasks_today > 0 else 0
        
        # Completion rates (this month) - using local timezone
        local_tz = get_current_timezone()
        local_now = timezone.now().astimezone(local_tz)
        start_of_month_local = local_now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        # Convert back to UTC for database query
        import datetime
        start_of_month_utc = start_of_month_local.astimezone(datetime.timezone.utc)
        
        tasks_this_month = get_user_tasks().filter(scheduled_time__gte=start_of_month_utc)
        total_tasks_month = tasks_this_month.count()
        completed_tasks_month = tasks_this_month.filter(status='completed').count()
        overdue_tasks_month = tasks_this_month.filter(status='overdue').count()
        
        context['monthly_completion_rate'] = (completed_tasks_month / total_tasks_month * 100) if total_tasks_month > 0 else 0
        context['monthly_overdue_rate'] = (overdue_tasks_month / total_tasks_month * 100) if total_tasks_month > 0 else 0
        context['pending_tasks_count'] = get_user_tasks().filter(status__in=['pending', 'overdue']).count()
        
        # Recent faults - only show pending and processing
        context['recent_faults'] = FaultReport.objects.filter(status__in=['pending', 'processing']).order_by('-created_at')[:10]
        # Recent tasks - only show today's tasks
        # Get user-filtered tasks and filter by today's date in local time
        all_tasks = get_user_tasks()
        recent_tasks = []
        for task in all_tasks:
            # Convert task scheduled time to local timezone
            local_scheduled_time = task.scheduled_time.astimezone(local_tz)
            if local_scheduled_time.date() == today:
                recent_tasks.append(task)
        
        # Sort by scheduled time in descending order
        recent_tasks.sort(key=lambda x: x.scheduled_time, reverse=True)
        # Limit to 20 tasks
        recent_tasks = recent_tasks[:20]
        
        # Debug information for recent tasks
        print(f"Recent tasks count: {len(recent_tasks)}")
        for task in recent_tasks:
            local_scheduled_time = task.scheduled_time.astimezone(local_tz)
            print(f"Recent task: {task.title}, Scheduled time (UTC): {task.scheduled_time}, Scheduled time (local): {local_scheduled_time}, Status: {task.status}")
        
        context['recent_tasks'] = recent_tasks
        
        return context

# Device Views
class DeviceListView(LoginRequiredMixin, GuestRequiredMixin, ListView):
    model = Device
    template_name = 'core/device_list.html'
    context_object_name = 'devices'
    paginate_by = None
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # Get filter parameters
        search_query = self.request.GET.get('search', '')
        status_filter = self.request.GET.get('status', '')
        category_filter = self.request.GET.get('category', '')
        
        # Apply filters
        if search_query:
            queryset = queryset.filter(
                Q(code__icontains=search_query) | 
                Q(name__icontains=search_query) |
                Q(location__icontains=search_query)
            )
        
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        if category_filter:
            queryset = queryset.filter(category_id=category_filter)
        
        # Filter by line
        line_filter = self.request.GET.get('line', '')
        if line_filter:
            queryset = queryset.filter(line=line_filter)
        
        return queryset.select_related('category', 'manager').order_by('code')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Add user group information to context
        context['is_superadmin'] = self.request.user.groups.filter(name='superadmin').exists()
        context['is_admin'] = self.request.user.groups.filter(name='admin').exists()
        context['is_inspector'] = self.request.user.groups.filter(name='inspector').exists()
        context['is_guest'] = self.request.user.groups.filter(name='guest').exists()
        
        # Add filter parameters to context
        context['search_query'] = self.request.GET.get('search', '')
        context['status_filter'] = self.request.GET.get('status', '')
        context['category_filter'] = self.request.GET.get('category', '')
        context['line_filter'] = self.request.GET.get('line', '')
        context['categories'] = Category.objects.all()
        # Get distinct lines for filter
        context['lines'] = Device.objects.values_list('line', flat=True).distinct().filter(line__isnull=False).exclude(line='')
        
        # Add count information
        context['total_count'] = Device.objects.count()
        context['filtered_count'] = len(self.get_queryset())
        
        return context

class DeviceDetailView(LoginRequiredMixin, GuestRequiredMixin, DetailView):
    model = Device
    template_name = 'core/device_detail.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Add user group information to context
        context['is_superadmin'] = self.request.user.groups.filter(name='superadmin').exists()
        context['is_admin'] = self.request.user.groups.filter(name='admin').exists()
        context['is_inspector'] = self.request.user.groups.filter(name='inspector').exists()
        context['is_guest'] = self.request.user.groups.filter(name='guest').exists()
        
        # Get distinct lines for filter
        context['lines'] = Device.objects.values_list('line', flat=True).distinct().filter(line__isnull=False).exclude(line='')
        
        # Get all devices for JavaScript filtering
        context['all_devices'] = Device.objects.all().values('id', 'name', 'line')
        
        return context

class DeviceCreateView(AdminRequiredMixin, CreateView):
    model = Device
    fields = ['code', 'name', 'category', 'line', 'model', 'location', 'manager', 'purchase_date', 'status']
    template_name = 'core/device_form.html'
    success_url = reverse_lazy('device_list')

    def form_valid(self, form):
        AuditLog.objects.create(user=self.request.user, action=f"添加设备: {form.instance.name}")
        return super().form_valid(form)

class DeviceUpdateView(AdminRequiredMixin, UpdateView):
    model = Device
    fields = ['name', 'category', 'line', 'model', 'location', 'manager', 'status']
    template_name = 'core/device_form.html'
    success_url = reverse_lazy('device_list')

    def form_valid(self, form):
        AuditLog.objects.create(user=self.request.user, action=f"修改设备: {form.instance.name}")
        return super().form_valid(form)

class DeviceImportView(AdminRequiredMixin, View):
    template_name = 'core/device_import.html'

    def get(self, request):
        return render(request, self.template_name)

    def post(self, request):
        if 'excel_file' not in request.FILES:
            messages.error(request, "请选择一个 Excel 文件上传。")
            return redirect('device_import')

        excel_file = request.FILES['excel_file']
        if not excel_file.name.endswith(('.xlsx', '.xls')):
            messages.error(request, "文件格式不正确，请上传 .xlsx 或 .xls 文件。")
            return redirect('device_import')

        try:
            workbook = load_workbook(excel_file)
            sheet = workbook.active
            
            # Assuming first row is header: 设备编号、设备名称、线体、位置、状态
            headers = [cell.value for cell in sheet[1]]
            expected_headers = ['设备编号', '设备名称', '线体', '位置', '状态']
            
            if headers[:len(expected_headers)] != expected_headers:
                messages.error(request, f"Excel 文件头不匹配。期望: {expected_headers}，实际: {headers[:len(expected_headers)]}")
                return redirect('device_import')

            imported_count = 0
            updated_count = 0
            errors = []

            for row_idx in range(2, sheet.max_row + 1): # Start from second row
                row_data = [cell.value for cell in sheet[row_idx]]
                if not any(row_data): # Skip empty rows
                    continue

                try:
                    code = str(row_data[0]).strip() if row_data[0] else None
                    name = str(row_data[1]).strip() if row_data[1] else None
                    line = str(row_data[2]).strip() if row_data[2] else None
                    location = str(row_data[3]).strip() if row_data[3] else None
                    status_str = str(row_data[4]).strip() if row_data[4] else '正常' # Default to normal

                    if not code or not name or not line or not location:
                        errors.append(f"第 {row_idx} 行数据不完整：设备编号、名称、线体和位置为必填项。")
                        continue
                    
                    # Map status string to model choices
                    status_map = {
                        '正常': 'normal',
                        '异常': 'abnormal',
                        '处理中': 'in_progress',
                        '报废': 'scrapped',
                    }
                    status = status_map.get(status_str, 'normal') # Default to normal if not recognized

                    device, created = Device.objects.update_or_create(
                        code=code,
                        defaults={
                            'name': name,
                            'line': line,
                            'location': location,
                            'status': status,
                            # category and manager can be set manually later or added to excel
                        }
                    )
                    if created:
                        imported_count += 1
                        AuditLog.objects.create(user=request.user, action=f"Excel 导入新增设备: {device.name} ({device.code})")
                    else:
                        updated_count += 1
                        AuditLog.objects.create(user=request.user, action=f"Excel 导入更新设备: {device.name} ({device.code})")

                except Exception as e:
                    errors.append(f"第 {row_idx} 行处理失败: {e}")
            
            if errors:
                for err in errors:
                    messages.warning(request, err)
                messages.info(request, f"Excel 导入完成，新增 {imported_count} 条，更新 {updated_count} 条，但存在一些问题。")
            else:
                messages.success(request, f"Excel 导入成功！新增 {imported_count} 条设备，更新 {updated_count} 条设备。")

        except Exception as e:
            messages.error(request, f"处理 Excel 文件时发生错误: {e}")
            return redirect('device_import')

        return redirect('device_list')

# Task Views
class TaskListView(LoginRequiredMixin, GuestRequiredMixin, ListView):
    model = InspectionTask
    template_name = 'core/task_list.html'
    context_object_name = 'tasks'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Add user group information to context
        context['is_superadmin'] = self.request.user.groups.filter(name='superadmin').exists()
        context['is_admin'] = self.request.user.groups.filter(name='admin').exists()
        context['is_inspector'] = self.request.user.groups.filter(name='inspector').exists()
        context['is_guest'] = self.request.user.groups.filter(name='guest').exists()
        
        # Add filter parameters to context
        context['search_query'] = self.request.GET.get('search', '')
        context['status_filter'] = self.request.GET.get('status', '')
        context['group_filter'] = self.request.GET.get('group', '')
        context['inspector_filter'] = self.request.GET.get('inspector', '')
        context['line_filter'] = self.request.GET.get('line', '')
        context['start_date'] = self.request.GET.get('start_date', '')
        context['end_date'] = self.request.GET.get('end_date', '')
        
        # Add filter options
        context['groups'] = InspectionGroup.objects.filter(is_active=True)
        context['inspectors'] = User.objects.filter(groups__name='inspector')
        context['statuses'] = InspectionTask.STATUS_CHOICES
        context['lines'] = Device.objects.values_list('line', flat=True).distinct().filter(line__isnull=False).exclude(line='')
        
        return context

    def get_queryset(self):
        qs = super().get_queryset().select_related('shift', 'device', 'inspector')
        
        # Update task statuses
        current_time = timezone.now()
        
        # Get local timezone
        from django.utils.timezone import get_current_timezone
        local_tz = get_current_timezone()
        
        # Convert current time to local timezone
        local_current_time = current_time.astimezone(local_tz)
        current_date = local_current_time.date()
        
        # Check pending tasks and mark as overdue if needed
        pending_tasks = qs.filter(status='pending')
        for task in pending_tasks:
            # Check if task has a shift and if it's a full-day shift
            is_full_day_shift = False
            if task.shift:
                # Check if shift name contains '全天' or code is 'all_day'
                if '全天' in task.shift.name or task.shift.code == 'all_day':
                    is_full_day_shift = True
            
            # For full-day shifts, check if the task date is in the past
            if is_full_day_shift:
                # Convert task scheduled time to local timezone
                local_scheduled_time = task.scheduled_time.astimezone(local_tz)
                task_date = local_scheduled_time.date()
                # For full-day shifts, mark as overdue if task date is in the past
                if task_date < current_date:
                    task.status = 'overdue'
                    task.save()
            else:
                # For regular shifts, mark as overdue if current time is after scheduled time
                if current_time > task.scheduled_time:
                    task.status = 'overdue'
                    task.save()
        
        # Check overdue tasks and reset to pending if needed (for full-day shifts)
        overdue_tasks = InspectionTask.objects.select_related('shift').filter(status='overdue')
        for task in overdue_tasks:
            # Check if task has a shift and if it's a full-day shift
            is_full_day_shift = False
            if task.shift:
                # Check if shift name contains '全天' or code is 'all_day'
                if '全天' in task.shift.name or task.shift.code == 'all_day':
                    is_full_day_shift = True
            
            # For full-day shifts, only reset to pending if task date is today or in the future
            if is_full_day_shift:
                # Convert task scheduled time to local timezone
                local_scheduled_time = task.scheduled_time.astimezone(local_tz)
                task_date = local_scheduled_time.date()
                if task_date >= current_date:
                    task.status = 'pending'
                    task.save()
        
        # Refresh queryset after update
        qs = super().get_queryset().select_related('shift', 'device', 'inspector')
        
        # Apply filters
        search_query = self.request.GET.get('search', '')
        if search_query:
            qs = qs.filter(Q(title__icontains=search_query) | Q(device__name__icontains=search_query) | Q(device__code__icontains=search_query))
        
        status_filter = self.request.GET.get('status', '')
        if status_filter:
            qs = qs.filter(status=status_filter)
        
        group_filter = self.request.GET.get('group', '')
        if group_filter:
            qs = qs.filter(group_id=group_filter)
        
        inspector_filter = self.request.GET.get('inspector', '')
        if inspector_filter:
            qs = qs.filter(inspector_id=inspector_filter)
        
        line_filter = self.request.GET.get('line', '')
        if line_filter:
            qs = qs.filter(device__line=line_filter)
        
        start_date = self.request.GET.get('start_date', '')
        end_date = self.request.GET.get('end_date', '')
        if start_date:
            qs = qs.filter(scheduled_time__gte=start_date)
        if end_date:
            qs = qs.filter(scheduled_time__lte=end_date + ' 23:59:59')
        
        # For inspectors, show their own tasks and tasks assigned to their groups
        if self.request.user.groups.filter(name='inspector').exists():
            qs = qs.filter(Q(inspector=self.request.user) | Q(group__members=self.request.user))
        
        # For admins, if assigned to inspection groups, filter by groups; otherwise show all
        if self.request.user.groups.filter(name='admin').exists():
            user_groups = self.request.user.inspection_groups.all()
            if user_groups.exists():
                qs = qs.filter(Q(inspector=self.request.user) | Q(group__in=user_groups))
        
        return qs

class TaskCreateView(AdminRequiredMixin, FormView):
    form_class = InspectionPlanForm
    template_name = 'core/task_form.html'
    success_url = reverse_lazy('task_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # Get distinct lines for form choices
        lines = list(Device.objects.values_list('line', flat=True).distinct().filter(line__isnull=False).exclude(line=''))
        line_choices = [('', '---------')] + [(line, line) for line in lines]
        kwargs.update({
            'line_choices': line_choices
        })
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Get distinct lines for filter
        context['lines'] = Device.objects.values_list('line', flat=True).distinct().filter(line__isnull=False).exclude(line='')
        
        # Get all devices for JavaScript filtering
        devices_data = list(Device.objects.all().values('id', 'name', 'line'))
        context['devices_json'] = json.dumps(devices_data)
        
        # Get all inspection groups with their members for JavaScript filtering
        groups_data = []
        for group in InspectionGroup.objects.filter(is_active=True):
            members = list(group.members.all().values('id', 'username'))
            groups_data.append({
                'id': group.id,
                'name': group.name,
                'members': members
            })
        context['groups_json'] = json.dumps(groups_data)
        
        return context

    def form_valid(self, form):
        device = form.cleaned_data['device']
        inspector = form.cleaned_data['inspector']
        group = form.cleaned_data['group']
        is_recurring = form.cleaned_data['is_recurring']
        
        if is_recurring:
            period = form.cleaned_data['period']
            shift = form.cleaned_data['shift']
            start_date = form.cleaned_data['start_date']
            end_date = form.cleaned_data['end_date']

            current_date = start_date
            tasks_created = 0
            while current_date <= end_date:
                scheduled_time = self._get_scheduled_time_for_shift(current_date, shift)
                shift_name = shift.name if shift else ''
                device_name = device.name if device else '设备'
                InspectionTask.objects.create(
                    title=f"{device_name} {current_date} {shift_name}班巡检",
                    device=device,
                    inspector=inspector,
                    group=group,
                    scheduled_time=scheduled_time,
                    is_recurring=True,
                    period=period,
                    shift=shift,
                    start_date=start_date,
                    end_date=end_date,
                    status='pending'
                )
                tasks_created += 1

                if period == 'daily':
                    current_date += datetime.timedelta(days=1)
                elif period == 'weekly':
                    current_date += datetime.timedelta(weeks=1)
                elif period == 'monthly':
                    # This is a simplified monthly increment, might need more robust logic for exact month ends
                    current_date = (current_date + datetime.timedelta(days=30)).replace(day=1)
                else:
                    break # Should not happen

            messages.success(self.request, f"成功创建 {tasks_created} 个周期性巡检任务。")
        else:
            # For single task, set scheduled time to now + 1 hour to prevent immediate overdue
            scheduled_time = timezone.now() + datetime.timedelta(hours=1)
            device_name = device.name if device else '设备'
            InspectionTask.objects.create(
                title=f"{device_name} 即时巡检",
                device=device,
                inspector=inspector,
                group=group,
                scheduled_time=scheduled_time,
                status='pending'
            )
            messages.success(self.request, f"成功创建即时巡检任务。")

        device_name = device.name if device else '未指定设备'
        AuditLog.objects.create(user=self.request.user, action=f"创建巡检计划: 设备 {device_name}")
        return super().form_valid(form)

    def _get_scheduled_time_for_shift(self, date, shift):
        if shift and hasattr(shift, 'start_time'):
            return datetime.datetime.combine(date, shift.start_time, tzinfo=timezone.get_current_timezone())
        return datetime.datetime.combine(date, datetime.time(9, 0, 0), tzinfo=timezone.get_current_timezone()) # Default

class TaskUpdateView(AdminRequiredMixin, UpdateView):
    model = InspectionTask
    form_class = forms.modelform_factory(InspectionTask, fields=['scheduled_time', 'shift'])
    template_name = 'core/task_update_form.html'
    success_url = reverse_lazy('task_list')

    def form_valid(self, form):
        old_task = self.get_object()
        new_scheduled_time = form.cleaned_data['scheduled_time']
        new_shift = form.cleaned_data['shift']
        
        # Update task title based on new scheduled time and shift
        shift_name = new_shift.name if new_shift else ''
        form.instance.title = f"{form.instance.device.name} {new_scheduled_time.date()} {shift_name}班巡检"
        
        # Check if task was overdue and new time is in the future or same day for full-day shifts, reset to pending
        current_time = timezone.now()
        
        # Check if task has a shift and if it's a full-day shift
        is_full_day_shift = False
        if new_shift:
            # Check if shift name contains '全天' or code is 'all_day'
            if '全天' in new_shift.name or new_shift.code == 'all_day':
                is_full_day_shift = True
        
        # For full-day shifts, always set status to pending
        if is_full_day_shift:
            form.instance.status = 'pending'
        elif old_task.status == 'overdue':
            # For regular shifts, reset to pending if new time is in the future
            if new_scheduled_time > current_time:
                form.instance.status = 'pending'
        
        messages.success(self.request, f"巡检任务时间和班次已成功调整。")
        AuditLog.objects.create(user=self.request.user, action=f"调整巡检任务时间: {form.instance.title}")
        return super().form_valid(form)

class TaskCancelView(AdminRequiredMixin, View):
    def get(self, request, pk):
        task = get_object_or_404(InspectionTask, pk=pk)
        
        if task.status == 'cancelled':
            return render(request, 'core/task_cancel_view.html', {'task': task})
        
        if task.status not in ['pending', 'overdue']:
            messages.warning(request, f"只有待巡检或已延期的任务才能取消。")
            return redirect('task_list')
        
        admin_users = User.objects.filter(groups__name__in=['superadmin', 'admin']).order_by('username')
        return render(request, 'core/task_cancel_form.html', {'task': task, 'admin_users': admin_users})
    
    def post(self, request, pk):
        task = get_object_or_404(InspectionTask, pk=pk)
        if task.status in ['pending', 'overdue']:
            cancelled_by_id = request.POST.get('cancelled_by', '').strip()
            cancel_reason = request.POST.get('cancel_reason', '').strip()
            
            errors = {}
            if not cancelled_by_id:
                errors['error_cancelled_by'] = '请选择确认人'
            if not cancel_reason:
                errors['error_cancel_reason'] = '请填写取消原因'
            
            if errors:
                admin_users = User.objects.filter(groups__name__in=['superadmin', 'admin']).order_by('username')
                return render(request, 'core/task_cancel_form.html', {'task': task, 'admin_users': admin_users, **errors})
            
            task.status = 'cancelled'
            task.cancel_reason = cancel_reason
            task.cancelled_by_id = cancelled_by_id
            task.save()
            
            cancelled_by_user = User.objects.get(pk=cancelled_by_id)
            AuditLog.objects.create(user=request.user, action=f"取消巡检任务: {task.title}, 确认人: {cancelled_by_user.username}, 原因: {cancel_reason}")
            messages.success(request, f"巡检任务已成功取消。")
        else:
            messages.warning(request, f"只有待巡检或已延期的任务才能取消。")
        return redirect('task_list')

# Inspection Record View
class InspectionRecordCreateView(InspectorRequiredMixin, CreateView):
    model = InspectionRecord
    fields = ['remarks', 'photo']
    template_name = 'core/inspection_form.html'
    success_url = reverse_lazy('task_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        task = get_object_or_404(InspectionTask, pk=self.kwargs['pk'])
        context['task'] = task
        
        # Get inspection items for the device's line
        device_line = task.device.line
        inspection_items = InspectionItem.objects.filter(
            line=device_line,
            is_active=True
        ).order_by('order')
        context['inspection_items'] = inspection_items
        
        return context

    def form_valid(self, form):
        task = get_object_or_404(InspectionTask, pk=self.kwargs['pk'])
        
        # Check if task already has a record
        if hasattr(task, 'record'):
            # If task status is pending, allow re-inspection by deleting old record
            if task.status == 'pending':
                task.record.delete()
            else:
                messages.error(self.request, f"该巡检任务已经完成，不能重复提交。")
                return redirect('task_list')
        
        # Check if the user is admin or superadmin
        is_admin = self.request.user.groups.filter(name__in=['superadmin', 'admin']).exists()
        
        # Time check: prevent completing tasks before scheduled time
        if not is_admin:
            current_time = timezone.now()
            
            # Check if task has a shift and if it's a full-day shift
            is_full_day_shift = False
            if task.shift:
                # Check if shift name contains '全天' or code is 'all_day'
                if '全天' in task.shift.name or task.shift.code == 'all_day':
                    is_full_day_shift = True
            
            # For full-day shifts, only check if it's the same day
            if is_full_day_shift:
                # Check if current date is the same as scheduled date
                # Convert to local time for comparison
                local_current_time = current_time.astimezone()
                local_scheduled_time = task.scheduled_time.astimezone()
                if local_current_time.date() != local_scheduled_time.date():
                    messages.error(self.request, f"巡检任务时间已过，当前日期与计划巡检日期不同。")
                    return redirect('task_list')
            else:
                # For regular shifts, use existing time check
                # Allow 1 hour grace period
                # For overdue tasks, skip time check
                if task.status != 'overdue' and current_time < task.scheduled_time - datetime.timedelta(hours=1):
                    messages.error(self.request, f"巡检任务时间未到，当前时间早于计划巡检时间1小时以上。")
                    return redirect('task_list')
        
        form.instance.task = task
        form.instance.inspector = self.request.user
        form.instance.location_captured = task.device.location
        form.instance.inspection_status = 'normal'
        
        # Save the record first
        self.object = form.save()
        
        # Process inspection items
        device_line = task.device.line
        inspection_items = InspectionItem.objects.filter(
            line=device_line,
            is_active=True
        ).order_by('order')
        
        has_any_abnormal = False
        
        for item in inspection_items:
            has_abnormal_str = self.request.POST.get(f'item_{item.id}_has_abnormal', 'false')
            has_abnormal = has_abnormal_str == 'true'
            
            if has_abnormal:
                has_any_abnormal = True
            
            # Create item result
            item_result = InspectionItemResult.objects.create(
                record=self.object,
                item=item,
                has_abnormal=has_abnormal
            )
            
            # Handle different item types
            if item.item_type == 'numeric':
                numeric_value = self.request.POST.get(f'item_{item.id}_numeric_value', '').strip()
                # Always save numeric value if provided, regardless of abnormal status
                if numeric_value:
                    item_result.numeric_value = numeric_value
                    # Check if value is out of range
                    if item.min_value is not None and float(numeric_value) < item.min_value:
                        item_result.has_abnormal = True
                        has_any_abnormal = True
                    if item.max_value is not None and float(numeric_value) > item.max_value:
                        item_result.has_abnormal = True
                        has_any_abnormal = True
            elif item.item_type == 'text':
                text_value = self.request.POST.get(f'item_{item.id}_text_value', '').strip()
                # Always save text value if provided
                if text_value:
                    item_result.text_value = text_value
            
            # Add remarks
            remarks = self.request.POST.get(f'item_{item.id}_remarks', '')
            if remarks:
                item_result.remarks = remarks
            
            item_result.save()
            
            # Create fault report for each abnormal item (方案A: 逐项触发)
            if has_abnormal and item.auto_create_fault:
                fault_description = f"巡检项异常: {item.name}\n巡检标准: {item.standard}\n"
                if item.item_type == 'numeric' and item_result.numeric_value:
                    fault_description += f"检查结果: {item_result.numeric_value} {item.unit}\n"
                elif item.item_type == 'text' and item_result.text_value:
                    fault_description += f"检查结果: {item_result.text_value}\n"
                elif item.item_type == 'boolean':
                    fault_description += f"检查结果: 有异常\n"
                if item_result.remarks:
                    fault_description += f"备注: {item_result.remarks}"
                
                FaultReport.objects.create(
                    device=task.device,
                    reporter=self.request.user,
                    level='important',
                    description=fault_description,
                    status='pending'
                )
        
        # Update inspection status based on item results
        if has_any_abnormal:
            self.object.inspection_status = 'abnormal'
            task.device.status = 'abnormal'
        else:
            self.object.inspection_status = 'normal'
            task.device.status = 'normal'
        
        self.object.save()
        task.device.save()
        
        # Update task status
        task.status = 'completed'
        task.save()
        
        AuditLog.objects.create(user=self.request.user, action=f"提交巡检记录: {task.title}")
        messages.success(self.request, f"巡检记录提交成功！")
        return redirect('task_list')

# Fault Views
class FaultListView(LoginRequiredMixin, GuestRequiredMixin, ListView):
    model = FaultReport
    template_name = 'core/fault_list.html'
    context_object_name = 'faults'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Add user group information to context
        context['is_superadmin'] = self.request.user.groups.filter(name='superadmin').exists()
        context['is_admin'] = self.request.user.groups.filter(name='admin').exists()
        context['is_inspector'] = self.request.user.groups.filter(name='inspector').exists()
        context['is_guest'] = self.request.user.groups.filter(name='guest').exists()
        
        # Add filter parameters to context
        context['search_query'] = self.request.GET.get('search', '')
        context['status_filter'] = self.request.GET.get('status', '')
        context['level_filter'] = self.request.GET.get('level', '')
        context['reporter_filter'] = self.request.GET.get('reporter', '')
        context['line_filter'] = self.request.GET.get('line', '')
        context['start_date'] = self.request.GET.get('start_date', '')
        context['end_date'] = self.request.GET.get('end_date', '')
        
        # Add filter options
        context['reporters'] = User.objects.filter(groups__name__in=['inspector', 'admin', 'superadmin'])
        context['statuses'] = FaultReport.STATUS_CHOICES
        context['levels'] = FaultReport.LEVEL_CHOICES
        context['lines'] = Device.objects.values_list('line', flat=True).distinct().filter(line__isnull=False).exclude(line='')
        
        return context
    
    def get_queryset(self):
        qs = super().get_queryset().select_related('device', 'reporter', 'repairman')
        
        # Apply filters
        search_query = self.request.GET.get('search', '')
        if search_query:
            qs = qs.filter(Q(description__icontains=search_query) | Q(device__name__icontains=search_query) | Q(device__code__icontains=search_query))
        
        status_filter = self.request.GET.get('status', '')
        if status_filter:
            qs = qs.filter(status=status_filter)
        
        level_filter = self.request.GET.get('level', '')
        if level_filter:
            qs = qs.filter(level=level_filter)
        
        reporter_filter = self.request.GET.get('reporter', '')
        if reporter_filter:
            qs = qs.filter(reporter_id=reporter_filter)
        
        line_filter = self.request.GET.get('line', '')
        if line_filter:
            qs = qs.filter(device__line=line_filter)
        
        start_date = self.request.GET.get('start_date', '')
        end_date = self.request.GET.get('end_date', '')
        if start_date:
            qs = qs.filter(created_at__gte=start_date)
        if end_date:
            qs = qs.filter(created_at__lte=end_date + ' 23:59:59')
        
        return qs

class FaultReportCreateView(LoginRequiredMixin, InspectorRequiredMixin, CreateView):
    model = FaultReport
    form_class = FaultReportForm
    template_name = 'core/fault_form.html'
    success_url = reverse_lazy('fault_list')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        # Get distinct lines for form choices
        lines = list(Device.objects.values_list('line', flat=True).distinct().filter(line__isnull=False).exclude(line=''))
        line_choices = [('', '---------')] + [(line, line) for line in lines]
        kwargs.update({
            'line_choices': line_choices
        })
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Get all devices for JavaScript filtering
        devices_data = list(Device.objects.all().values('id', 'name', 'line'))
        context['devices_json'] = json.dumps(devices_data)
        return context

    def form_valid(self, form):
        form.instance.reporter = self.request.user
        form.instance.device.status = 'abnormal'
        form.instance.device.save()
        AuditLog.objects.create(user=self.request.user, action=f"上报故障: {form.instance.device.name}")
        return super().form_valid(form)

class FaultResolveView(InspectorRequiredMixin, UpdateView):
    model = FaultReport
    context_object_name = 'fault'
    fields = ['repair_notes', 'status']
    template_name = 'core/fault_resolve_form.html'
    success_url = reverse_lazy('fault_list')

    def form_valid(self, form):
        if form.instance.status == 'resolved':
            form.instance.resolved_at = timezone.now()
            form.instance.repairman = self.request.user
            # Check if there are any other pending faults for this device
            has_other_pending_faults = FaultReport.objects.filter(
                device=form.instance.device,
                status='pending'
            ).exclude(pk=form.instance.pk).exists()

            if not has_other_pending_faults:
                form.instance.device.status = 'normal'
                form.instance.device.save()
        
        AuditLog.objects.create(user=self.request.user, action=f"处理故障: {form.instance.device.name}")
        return super().form_valid(form)

class DeviceInspectQRView(LoginRequiredMixin, InspectorRequiredMixin, View):
    def get(self, request, device_code):
        device = get_object_or_404(Device, code=device_code)
        inspector = request.user

        # Check for an existing pending task for this device and inspector
        existing_task = InspectionTask.objects.filter(
            device=device,
            inspector=inspector,
            status='pending'
        ).first()

        if existing_task:
            messages.info(request, f"您有一个针对设备 {device.name} 的待巡检任务，已为您跳转。")
            return redirect('task_inspect', pk=existing_task.pk)
        else:
            # Create a new ad-hoc inspection task
            new_task = InspectionTask.objects.create(
                title=f"{device.name} 即时巡检",
                device=device,
                inspector=inspector,
                scheduled_time=timezone.now(),
                status='pending'
            )
            messages.success(request, f"已为您创建针对设备 {device.name} 的即时巡检任务。")
            return redirect('task_inspect', pk=new_task.pk)

class DeviceFaultReportQRView(LoginRequiredMixin, GuestRequiredMixin, CreateView):
    model = FaultReport
    fields = ['level', 'description', 'photo']
    template_name = 'core/fault_form.html'
    success_url = reverse_lazy('fault_list')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        device_code = self.kwargs.get('device_code')
        device = get_object_or_404(Device, code=device_code)
        context['device'] = device
        return context

    def form_valid(self, form):
        device_code = self.kwargs.get('device_code')
        device = get_object_or_404(Device, code=device_code)
        form.instance.device = device
        form.instance.reporter = self.request.user
        # Update device status to abnormal
        device.status = 'abnormal'
        device.save()
        AuditLog.objects.create(user=self.request.user, action=f"上报故障: {device.name}")
        messages.success(self.request, f"故障上报成功！")
        return super().form_valid(form)

# Test view for has_group tag
def test_has_group(request):
    context = {
        'user': request.user,
        'is_superadmin': request.user.groups.filter(name='superadmin').exists() if request.user.is_authenticated else False,
        'is_admin': request.user.groups.filter(name='admin').exists() if request.user.is_authenticated else False,
        'is_inspector': request.user.groups.filter(name='inspector').exists() if request.user.is_authenticated else False,
        'is_guest': request.user.groups.filter(name='guest').exists() if request.user.is_authenticated else False
    }
    return render(request, 'test_has_group.html', context)

# User Management Views
class UserListView(AdminRequiredMixin, ListView):
    model = User
    template_name = 'core/user_list.html'
    context_object_name = 'users'

class UserCreateView(AdminRequiredMixin, CreateView):
    model = User
    form_class = UserCreationForm
    template_name = 'core/user_form.html'
    success_url = reverse_lazy('user_list')
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['current_user'] = self.request.user
        return kwargs
    
    def form_valid(self, form):
        user = form.save()
        messages.success(self.request, f"用户 {user.username} 创建成功！")
        return super().form_valid(form)

class UserUpdateView(AdminRequiredMixin, UpdateView):
    model = User
    form_class = UserChangeForm
    template_name = 'core/user_form.html'
    success_url = reverse_lazy('user_list')
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['current_user'] = self.request.user
        return kwargs
    
    def form_valid(self, form):
        user = form.save()
        messages.success(self.request, f"用户 {user.username} 更新成功！")
        return super().form_valid(form)

class UserDeleteView(AdminRequiredMixin, DeleteView):
    model = User
    template_name = 'core/user_confirm_delete.html'
    success_url = reverse_lazy('user_list')
    
    def delete(self, request, *args, **kwargs):
        user = self.get_object()
        messages.success(self.request, f"用户 {user.username} 删除成功！")
        return super().delete(request, *args, **kwargs)

class ShiftListView(AdminRequiredMixin, ListView):
    model = Shift
    template_name = 'core/shift_list.html'
    context_object_name = 'shifts'
    ordering = ['code']

class ShiftCreateView(AdminRequiredMixin, CreateView):
    model = Shift
    template_name = 'core/shift_form.html'
    fields = ['name', 'code', 'start_time', 'end_time', 'description', 'is_active']
    success_url = reverse_lazy('shift_list')
    
    def form_valid(self, form):
        messages.success(self.request, f"班次 {form.instance.name} 创建成功！")
        return super().form_valid(form)

class ShiftUpdateView(AdminRequiredMixin, UpdateView):
    model = Shift
    template_name = 'core/shift_form.html'
    fields = ['name', 'code', 'start_time', 'end_time', 'description', 'is_active']
    success_url = reverse_lazy('shift_list')
    
    def form_valid(self, form):
        messages.success(self.request, f"班次 {form.instance.name} 更新成功！")
        return super().form_valid(form)

class ShiftDeleteView(AdminRequiredMixin, DeleteView):
    model = Shift
    template_name = 'core/shift_confirm_delete.html'
    success_url = reverse_lazy('shift_list')
    
    def delete(self, request, *args, **kwargs):
        shift = self.get_object()
        messages.success(self.request, f"班次 {shift.name} 删除成功！")
        return super().delete(request, *args, **kwargs)

# Inspection Group Views
class InspectionGroupListView(AdminRequiredMixin, ListView):
    model = InspectionGroup
    template_name = 'core/group_list.html'
    context_object_name = 'groups'
    ordering = ['name']

class InspectionGroupCreateView(AdminRequiredMixin, CreateView):
    model = InspectionGroup
    form_class = InspectionGroupForm
    template_name = 'core/group_form.html'
    success_url = reverse_lazy('group_list')
    
    def form_valid(self, form):
        messages.success(self.request, f"巡检组 {form.instance.name} 创建成功！")
        return super().form_valid(form)

class InspectionGroupUpdateView(AdminRequiredMixin, UpdateView):
    model = InspectionGroup
    form_class = InspectionGroupForm
    template_name = 'core/group_form.html'
    success_url = reverse_lazy('group_list')
    
    def form_valid(self, form):
        messages.success(self.request, f"巡检组 {form.instance.name} 更新成功！")
        return super().form_valid(form)

class InspectionGroupDeleteView(AdminRequiredMixin, DeleteView):
    model = InspectionGroup
    template_name = 'core/group_confirm_delete.html'
    success_url = reverse_lazy('group_list')
    
    def delete(self, request, *args, **kwargs):
        group = self.get_object()
        messages.success(self.request, f"巡检组 {group.name} 删除成功！")
        return super().delete(request, *args, **kwargs)

# Inspection Item Views
class InspectionItemListView(AdminRequiredMixin, ListView):
    model = InspectionItem
    template_name = 'core/inspection_item_list.html'
    context_object_name = 'items'
    
    def get_queryset(self):
        qs = super().get_queryset()
        line_filter = self.request.GET.get('line', '')
        if line_filter:
            qs = qs.filter(line=line_filter)
        return qs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['lines'] = Device.objects.values_list('line', flat=True).distinct().filter(line__isnull=False).exclude(line='')
        context['line_filter'] = self.request.GET.get('line', '')
        return context

class InspectionItemCreateView(AdminRequiredMixin, CreateView):
    model = InspectionItem
    form_class = InspectionItemForm
    template_name = 'core/inspection_item_form.html'
    success_url = reverse_lazy('inspection_item_list')
    
    def form_valid(self, form):
        messages.success(self.request, f"巡检项 {form.instance.name} 创建成功！")
        return super().form_valid(form)

class InspectionItemUpdateView(AdminRequiredMixin, UpdateView):
    model = InspectionItem
    form_class = InspectionItemForm
    template_name = 'core/inspection_item_form.html'
    success_url = reverse_lazy('inspection_item_list')
    
    def form_valid(self, form):
        messages.success(self.request, f"巡检项 {form.instance.name} 更新成功！")
        return super().form_valid(form)

class InspectionItemDeleteView(AdminRequiredMixin, DeleteView):
    model = InspectionItem
    template_name = 'core/inspection_item_confirm_delete.html'
    success_url = reverse_lazy('inspection_item_list')
    
    def delete(self, request, *args, **kwargs):
        item = self.get_object()
        messages.success(self.request, f"巡检项 {item.name} 删除成功！")
        return super().delete(request, *args, **kwargs)

class InspectionRecordDetailView(LoginRequiredMixin, GuestRequiredMixin, DetailView):
    model = InspectionRecord
    template_name = 'core/inspection_record_detail.html'
    context_object_name = 'record'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['is_superadmin'] = self.request.user.groups.filter(name='superadmin').exists()
        context['is_admin'] = self.request.user.groups.filter(name='admin').exists()
        context['is_inspector'] = self.request.user.groups.filter(name='inspector').exists()
        context['is_guest'] = self.request.user.groups.filter(name='guest').exists()
        return context

def export_report(request):
    from django.utils.timezone import get_current_timezone
    local_tz = get_current_timezone()
    
    def format_local_time(dt):
        if dt:
            return dt.astimezone(local_tz).strftime('%Y-%m-%d %H:%M')
        return ''
    
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=inspection_report.xlsx'
    
    wb = Workbook()
    ws = wb.active
    ws.title = "设备巡检报告"
    
    # Add headers
    headers = ['设备编号', '设备名称', '线体', '巡检员', '巡检时间', '巡检状态', '巡检项名称', '巡检项类型', '巡检标准', '检查结果', '是否有异常', '备注', '整体备注']
    for col_num, header in enumerate(headers, 1):
        ws.cell(row=1, column=col_num, value=header)
    
    # Add data
    records = InspectionRecord.objects.select_related('task', 'task__device', 'inspector').prefetch_related('item_results__item').all().order_by('-inspection_time')
    
    row_num = 2
    for record in records:
        item_results = record.item_results.all()
        
        if not item_results:
            ws.cell(row=row_num, column=1, value=record.task.device.code)
            ws.cell(row=row_num, column=2, value=record.task.device.name)
            ws.cell(row=row_num, column=3, value=record.task.device.line)
            ws.cell(row=row_num, column=4, value=record.inspector.username if record.inspector else '')
            ws.cell(row=row_num, column=5, value=format_local_time(record.inspection_time))
            ws.cell(row=row_num, column=6, value='正常' if record.inspection_status == 'normal' else '异常')
            ws.cell(row=row_num, column=7, value='')
            ws.cell(row=row_num, column=8, value='')
            ws.cell(row=row_num, column=9, value='')
            ws.cell(row=row_num, column=10, value='')
            ws.cell(row=row_num, column=11, value='')
            ws.cell(row=row_num, column=12, value='')
            ws.cell(row=row_num, column=13, value=record.remarks or '')
            row_num += 1
        else:
            for result in item_results:
                item_type_map = {'boolean': '有无异常', 'numeric': '数值输入', 'text': '文本描述'}
                item_type = item_type_map.get(result.item.item_type, result.item.item_type)
                
                if result.item.item_type == 'boolean':
                    result_value = '有异常' if result.has_abnormal else '无异常'
                elif result.item.item_type == 'numeric':
                    result_value = f"{result.numeric_value} {result.item.unit}" if result.numeric_value else ''
                else:
                    result_value = result.text_value or ''
                
                ws.cell(row=row_num, column=1, value=record.task.device.code)
                ws.cell(row=row_num, column=2, value=record.task.device.name)
                ws.cell(row=row_num, column=3, value=record.task.device.line)
                ws.cell(row=row_num, column=4, value=record.inspector.username if record.inspector else '')
                ws.cell(row=row_num, column=5, value=format_local_time(record.inspection_time))
                ws.cell(row=row_num, column=6, value='正常' if record.inspection_status == 'normal' else '异常')
                ws.cell(row=row_num, column=7, value=result.item.name)
                ws.cell(row=row_num, column=8, value=item_type)
                ws.cell(row=row_num, column=9, value=result.item.standard or '')
                ws.cell(row=row_num, column=10, value=result_value)
                ws.cell(row=row_num, column=11, value='是' if result.has_abnormal else '否')
                ws.cell(row=row_num, column=12, value=result.remarks or '')
                ws.cell(row=row_num, column=13, value=record.remarks or '')
                row_num += 1
    
    wb.save(response)
    return response

def export_tasks(request):
    from django.utils.timezone import get_current_timezone
    local_tz = get_current_timezone()
    
    def format_local_time(dt):
        if dt:
            return dt.astimezone(local_tz).strftime('%Y-%m-%d %H:%M:%S')
        return ''
    
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="inspection_tasks.xlsx"'
    
    wb = Workbook()
    ws = wb.active
    ws.title = "巡检任务"
    
    # Add headers
    headers = ['任务标题', '设备名称', '设备编号', '线体', '巡检员', '计划时间', '状态', '创建时间']
    for col_num, header in enumerate(headers, 1):
        ws.cell(row=1, column=col_num, value=header)
    
    # Get filtered tasks
    qs = InspectionTask.objects.select_related('device', 'inspector', 'shift').all()
    
    # Apply filters
    search_query = request.GET.get('search', '')
    if search_query:
        qs = qs.filter(Q(title__icontains=search_query) | Q(device__name__icontains=search_query) | Q(device__code__icontains=search_query))
    
    status_filter = request.GET.get('status', '')
    if status_filter:
        qs = qs.filter(status=status_filter)
    
    inspector_filter = request.GET.get('inspector', '')
    if inspector_filter:
        qs = qs.filter(inspector_id=inspector_filter)
    
    line_filter = request.GET.get('line', '')
    if line_filter:
        qs = qs.filter(device__line=line_filter)
    
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    if start_date:
        qs = qs.filter(scheduled_time__gte=start_date)
    if end_date:
        qs = qs.filter(scheduled_time__lte=end_date + ' 23:59:59')
    
    # For inspectors, only show their own tasks
    if request.user.groups.filter(name='inspector').exists():
        qs = qs.filter(inspector=request.user)
    
    # Add data
    for row_num, task in enumerate(qs, 2):
        ws.cell(row=row_num, column=1, value=task.title)
        ws.cell(row=row_num, column=2, value=task.device.name)
        ws.cell(row=row_num, column=3, value=task.device.code)
        ws.cell(row=row_num, column=4, value=task.device.line)
        ws.cell(row=row_num, column=5, value=task.inspector.username if task.inspector else '')
        ws.cell(row=row_num, column=6, value=format_local_time(task.scheduled_time))
        ws.cell(row=row_num, column=7, value=dict(InspectionTask.STATUS_CHOICES).get(task.status, task.status))
        ws.cell(row=row_num, column=8, value=format_local_time(task.created_at))
    
    wb.save(response)
    return response

def export_faults(request):
    from django.utils.timezone import get_current_timezone
    local_tz = get_current_timezone()
    
    def format_local_time(dt):
        if dt:
            return dt.astimezone(local_tz).strftime('%Y-%m-%d %H:%M:%S')
        return ''
    
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="fault_reports.xlsx"'
    
    wb = Workbook()
    ws = wb.active
    ws.title = "故障上报"
    
    # Add headers
    headers = ['设备名称', '设备编号', '线体', '故障等级', '故障描述', '上报人', '上报时间', '状态', '维修人', '维修备注', '解决时间']
    for col_num, header in enumerate(headers, 1):
        ws.cell(row=1, column=col_num, value=header)
    
    # Get filtered faults
    qs = FaultReport.objects.select_related('device', 'reporter', 'repairman').all()
    
    # Apply filters
    search_query = request.GET.get('search', '')
    if search_query:
        qs = qs.filter(Q(description__icontains=search_query) | Q(device__name__icontains=search_query) | Q(device__code__icontains=search_query))
    
    status_filter = request.GET.get('status', '')
    if status_filter:
        qs = qs.filter(status=status_filter)
    
    level_filter = request.GET.get('level', '')
    if level_filter:
        qs = qs.filter(level=level_filter)
    
    reporter_filter = request.GET.get('reporter', '')
    if reporter_filter:
        qs = qs.filter(reporter_id=reporter_filter)
    
    line_filter = request.GET.get('line', '')
    if line_filter:
        qs = qs.filter(device__line=line_filter)
    
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    if start_date:
        qs = qs.filter(created_at__gte=start_date)
    if end_date:
        qs = qs.filter(created_at__lte=end_date + ' 23:59:59')
    
    # Add data
    for row_num, fault in enumerate(qs, 2):
        ws.cell(row=row_num, column=1, value=fault.device.name)
        ws.cell(row=row_num, column=2, value=fault.device.code)
        ws.cell(row=row_num, column=3, value=fault.device.line)
        ws.cell(row=row_num, column=4, value=dict(FaultReport.LEVEL_CHOICES).get(fault.level, fault.level))
        ws.cell(row=row_num, column=5, value=fault.description)
        ws.cell(row=row_num, column=6, value=fault.reporter.username if fault.reporter else '')
        ws.cell(row=row_num, column=7, value=format_local_time(fault.created_at))
        ws.cell(row=row_num, column=8, value=dict(FaultReport.STATUS_CHOICES).get(fault.status, fault.status))
        ws.cell(row=row_num, column=9, value=fault.repairman.username if fault.repairman else '')
        ws.cell(row=row_num, column=10, value=fault.repair_notes)
        ws.cell(row=row_num, column=11, value=format_local_time(fault.resolved_at))
    
    wb.save(response)
    return response

class TaskCancelReasonView(LoginRequiredMixin, View):
    def get(self, request, pk):
        task = get_object_or_404(InspectionTask, pk=pk)
        
        if task.status != 'cancelled':
            messages.warning(request, f"只有已取消的任务才能查看取消原因。")
            return redirect('task_list')
        
        return render(request, 'core/task_cancel_view.html', {'task': task})
