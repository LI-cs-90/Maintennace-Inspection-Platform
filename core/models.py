from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import qrcode
from io import BytesIO
from django.core.files import File
from PIL import Image

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')

    def __str__(self):
        return f"{self.user.username} Profile"

class InspectionGroup(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name='巡检组名称')
    description = models.TextField(blank=True, verbose_name='巡检组描述')
    members = models.ManyToManyField(User, related_name='inspection_groups', verbose_name='组成员')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    
    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name = '巡检组'
        verbose_name_plural = '巡检组'

class Category(models.Model):
    name = models.CharField(max_length=100, verbose_name='分类名称')
    description = models.TextField(blank=True, verbose_name='分类描述')

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = '设备分类'
        verbose_name_plural = '设备分类'

class Device(models.Model):
    STATUS_CHOICES = (
        ('normal', '正常'),
        ('abnormal', '异常'),
        ('in_progress', '处理中'),
        ('scrapped', '报废'),
    )
    code = models.CharField(max_length=50, unique=True, verbose_name='设备编号')
    name = models.CharField(max_length=100, verbose_name='设备名称')
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='设备分类')
    line = models.CharField(max_length=100, blank=False, verbose_name='线体')
    model = models.CharField(max_length=100, blank=True, verbose_name='型号')
    location = models.CharField(max_length=255, verbose_name='位置')
    manager = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='负责人')
    purchase_date = models.DateField(null=True, blank=True, verbose_name='采购日期')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='normal', verbose_name='状态')
    qr_code = models.ImageField(upload_to='qr_codes/', blank=True, verbose_name='二维码')

    def save(self, *args, **kwargs):
        if not self.qr_code:
            # Encode a full URL for the QR code (using ngrok URL)
            # Note: This should be updated with the actual ngrok URL
            base_url = "https://gab-aspirate-corned.ngrok-free.dev"
            qr_data = f"{base_url}/devices/{self.code}/fault_report/"
            
            # Create QR code with higher version to support longer URLs
            qr = qrcode.QRCode(
                version=10,  # Higher version to support longer URLs (up to 295 bytes)
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4
            )
            qr.add_data(qr_data)
            qr.make(fit=True)
            img = qr.make_image(fill='black', back_color='white')
            buffer = BytesIO()
            img.save(buffer, format='PNG')
            filename = f'qr_{self.code}.png'
            self.qr_code.save(filename, File(buffer), save=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.code})"

    class Meta:
        verbose_name = '设备台账'
        verbose_name_plural = '设备台账'

class Shift(models.Model):
    name = models.CharField(max_length=50, unique=True, verbose_name='班次名称')
    code = models.CharField(max_length=20, unique=True, verbose_name='班次代码')
    start_time = models.TimeField(verbose_name='开始时间')
    end_time = models.TimeField(verbose_name='结束时间')
    description = models.TextField(blank=True, verbose_name='班次描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    
    def __str__(self):
        return f"{self.name} ({self.start_time}-{self.end_time})"
    
    class Meta:
        verbose_name = '班次配置'
        verbose_name_plural = '班次配置'
        ordering = ['code']

class InspectionTask(models.Model):
    STATUS_CHOICES = (
        ('pending', '待巡检'),
        ('completed', '已完成'),
        ('overdue', '已延期'),
        ('cancelled', '已取消'),
    )
    PERIOD_CHOICES = (
        ('daily', '每日'),
        ('weekly', '每周'),
        ('monthly', '每月'),
    )
    SHIFT_CHOICES = (
        ('morning', '早班'),
        ('noon', '中班'),
        ('night', '晚班'),
    )
    title = models.CharField(max_length=200, verbose_name='任务标题')
    device = models.ForeignKey(Device, on_delete=models.CASCADE, verbose_name='设备')
    inspector = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, verbose_name='巡检员')
    group = models.ForeignKey(InspectionGroup, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='巡检组')
    scheduled_time = models.DateTimeField(verbose_name='计划时间')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='任务状态')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    cancel_reason = models.TextField(blank=True, null=True, verbose_name='取消原因')
    cancelled_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='cancelled_tasks', verbose_name='确认人')

    # New fields for recurring tasks
    is_recurring = models.BooleanField(default=False, verbose_name='是否周期性任务')
    period = models.CharField(max_length=10, choices=PERIOD_CHOICES, blank=True, null=True, verbose_name='周期')
    shift = models.ForeignKey(Shift, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='班次')
    start_date = models.DateField(blank=True, null=True, verbose_name='开始日期')
    end_date = models.DateField(blank=True, null=True, verbose_name='结束日期')

    def __str__(self):
        return f"{self.title} - {self.device.name}"

    class Meta:
        verbose_name = '巡检任务'
        verbose_name_plural = '巡检任务'

class InspectionRecord(models.Model):
    STATUS_CHOICES = (
        ('normal', '无异常'),
        ('abnormal', '有异常'),
    )
    task = models.OneToOneField(InspectionTask, on_delete=models.CASCADE, related_name='record', verbose_name='任务')
    inspector = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='巡检人')
    inspection_time = models.DateTimeField(default=timezone.now, verbose_name='巡检时间')
    
    # Simplified inspection status
    inspection_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='normal', verbose_name='巡检状态')
    
    remarks = models.TextField(blank=True, verbose_name='备注')
    photo = models.ImageField(upload_to='inspection_photos/', blank=True, null=True, verbose_name='现场照片')
    location_captured = models.CharField(max_length=255, blank=True, verbose_name='自动记录位置')

    def __str__(self):
        return f"记录: {self.task.title}"

    class Meta:
        verbose_name = '巡检记录'
        verbose_name_plural = '巡检记录'

class InspectionItem(models.Model):
    TYPE_CHOICES = (
        ('boolean', '有无异常'),
        ('numeric', '数值输入'),
        ('text', '文本描述'),
    )
    
    line = models.CharField(max_length=100, verbose_name='线体')
    name = models.CharField(max_length=200, verbose_name='巡检项名称')
    standard = models.TextField(verbose_name='巡检标准')
    item_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='boolean', verbose_name='类型')
    unit = models.CharField(max_length=20, blank=True, verbose_name='单位')
    min_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='最小值')
    max_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='最大值')
    order = models.IntegerField(default=0, verbose_name='排序')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    auto_create_fault = models.BooleanField(default=True, verbose_name='异常时自动创建工单')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    def __str__(self):
        return f"{self.line} - {self.name}"

    class Meta:
        verbose_name = '巡检项配置'
        verbose_name_plural = '巡检项配置'
        ordering = ['line', 'order']

class InspectionItemResult(models.Model):
    record = models.ForeignKey(InspectionRecord, on_delete=models.CASCADE, related_name='item_results', verbose_name='巡检记录')
    item = models.ForeignKey(InspectionItem, on_delete=models.CASCADE, verbose_name='巡检项')
    has_abnormal = models.BooleanField(default=False, verbose_name='是否有异常')
    numeric_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='数值结果')
    text_value = models.TextField(blank=True, verbose_name='文本结果')
    remarks = models.TextField(blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    def __str__(self):
        return f"{self.item.name} - {'异常' if self.has_abnormal else '正常'}"

    class Meta:
        verbose_name = '巡检项结果'
        verbose_name_plural = '巡检项结果'
        ordering = ['item__order']

class FaultReport(models.Model):
    LEVEL_CHOICES = (
        ('normal', '一般'),
        ('important', '重要'),
        ('urgent', '紧急'),
    )
    STATUS_CHOICES = (
        ('pending', '待处理'),
        ('processing', '处理中'),
        ('resolved', '已解决'),
    )
    device = models.ForeignKey(Device, on_delete=models.CASCADE, verbose_name='设备')
    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reported_faults', verbose_name='上报人')
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default='normal', verbose_name='故障等级')
    description = models.TextField(verbose_name='故障描述')
    photo = models.ImageField(upload_to='fault_photos/', blank=True, null=True, verbose_name='故障照片')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='维修状态')
    repair_notes = models.TextField(blank=True, verbose_name='维修备注')
    repairman = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_faults', verbose_name='维修人')
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='解决时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='上报时间')

    def __str__(self):
        return f"故障: {self.device.name} - {self.get_level_display()}"

    class Meta:
        verbose_name = '故障上报'
        verbose_name_plural = '故障上报'

class AuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, verbose_name='操作人')
    action = models.CharField(max_length=255, verbose_name='操作内容')
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name='时间')

    class Meta:
        verbose_name = '操作日志'
        verbose_name_plural = '操作日志'
