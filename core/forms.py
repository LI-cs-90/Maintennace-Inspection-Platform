from django import forms
from .models import InspectionTask, Device, FaultReport, Shift, InspectionGroup, InspectionItem
from django.contrib.auth.models import User, Group
from django.contrib.auth.forms import UserCreationForm as DjangoUserCreationForm
from django.contrib.auth.forms import UserChangeForm as DjangoUserChangeForm

class InspectionPlanForm(forms.Form):
    line = forms.ChoiceField(label="选择线体", required=True, choices=[])
    device = forms.ModelChoiceField(queryset=Device.objects.all(), label="选择设备")
    inspector = forms.ModelChoiceField(queryset=User.objects.all(), label="指派巡检员", required=False)
    group = forms.ModelChoiceField(queryset=InspectionGroup.objects.filter(is_active=True), label="指派巡检组", required=True)
    
    def __init__(self, *args, **kwargs):
        line_choices = kwargs.pop('line_choices', [])
        super().__init__(*args, **kwargs)
        if line_choices:
            self.fields['line'].choices = line_choices
    
    is_recurring = forms.BooleanField(label="是否周期性任务", required=False)
    period = forms.ChoiceField(choices=InspectionTask.PERIOD_CHOICES, label="巡检周期", required=False)
    shift = forms.ModelChoiceField(queryset=Shift.objects.filter(is_active=True), label="巡检班次", required=False)
    start_date = forms.DateField(label="开始日期", widget=forms.DateInput(attrs={'type': 'date'}), required=False)
    end_date = forms.DateField(label="结束日期", widget=forms.DateInput(attrs={'type': 'date'}), required=False)
    
    def clean(self):
        cleaned_data = super().clean()
        
        # Check inspector/group requirements
        inspector = cleaned_data.get('inspector')
        group = cleaned_data.get('group')
        
        # Prevent selecting both inspector and group
        if inspector and group:
            self.add_error('inspector', "只能选择巡检员或巡检组中的一个")
            self.add_error('group', "只能选择巡检员或巡检组中的一个")
        
        # Check recurring task requirements
        is_recurring = cleaned_data.get('is_recurring')
        period = cleaned_data.get('period')
        shift = cleaned_data.get('shift')
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')

        if is_recurring:
            if not period:
                self.add_error('period', "周期性任务必须选择巡检周期。")
            if not shift:
                self.add_error('shift', "周期性任务必须选择巡检班次。")
            if not start_date:
                self.add_error('start_date', "周期性任务必须选择开始日期。")
            if not end_date:
                self.add_error('end_date', "周期性任务必须选择结束日期。")
            if start_date and end_date and start_date > end_date:
                self.add_error('end_date', "结束日期不能早于开始日期。")
        
        return cleaned_data

class InspectionGroupForm(forms.ModelForm):
    members = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(groups__name='inspector'),
        label="组成员",
        widget=forms.CheckboxSelectMultiple,
        required=False
    )
    
    class Meta:
        model = InspectionGroup
        fields = ['name', 'description', 'members', 'is_active']

class InspectionItemForm(forms.ModelForm):
    line = forms.ChoiceField(
        choices=[],
        label='线体',
        required=True
    )
    
    class Meta:
        model = InspectionItem
        fields = ['line', 'name', 'standard', 'item_type', 'unit', 'min_value', 'max_value', 'order', 'is_active', 'auto_create_fault']
        widgets = {
            'standard': forms.Textarea(attrs={'rows': 3}),
            'unit': forms.TextInput(attrs={'placeholder': '如: °C, MPa, mm'}),
            'min_value': forms.NumberInput(attrs={'step': '0.01'}),
            'max_value': forms.NumberInput(attrs={'step': '0.01'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Get distinct lines from Device model
        lines = list(Device.objects.values_list('line', flat=True).distinct().filter(line__isnull=False).exclude(line=''))
        line_choices = [(line, line) for line in lines]
        
        # Add empty option as first choice
        if line_choices:
            self.fields['line'].choices = [('', '请选择线体')] + line_choices
        else:
            self.fields['line'].choices = [('', '暂无线体数据')]
        
        self.fields['line'].widget.attrs['class'] = 'form-control'

    def clean(self):
        cleaned_data = super().clean()
        item_type = cleaned_data.get('item_type')
        min_value = cleaned_data.get('min_value')
        max_value = cleaned_data.get('max_value')

        if item_type == 'numeric':
            if not min_value and not max_value:
                self.add_error('min_value', '数值类型必须设置最小值或最大值')
            if min_value and max_value and min_value > max_value:
                self.add_error('max_value', '最大值不能小于最小值')

        return cleaned_data

class FaultReportForm(forms.ModelForm):
    line = forms.ChoiceField(label="选择线体", required=False, choices=[])
    
    class Meta:
        model = FaultReport
        fields = ['line', 'device', 'level', 'description', 'photo']
    
    def __init__(self, *args, **kwargs):
        line_choices = kwargs.pop('line_choices', [])
        super().__init__(*args, **kwargs)
        if line_choices:
            self.fields['line'].choices = line_choices

class UserCreationForm(DjangoUserCreationForm):
    def __init__(self, *args, **kwargs):
        current_user = kwargs.pop('current_user', None)
        super().__init__(*args, **kwargs)
        
        # Filter groups based on current user's permissions
        if current_user and current_user.groups.filter(name='admin').exists() and not current_user.groups.filter(name='superadmin').exists():
            # Admin users cannot create superadmin users
            self.fields['groups'].queryset = Group.objects.exclude(name='superadmin')
    
    groups = forms.ModelMultipleChoiceField(
        queryset=Group.objects.all(),
        label="权限组",
        widget=forms.CheckboxSelectMultiple,
        required=True
    )
    
    inspection_groups = forms.ModelMultipleChoiceField(
        queryset=InspectionGroup.objects.filter(is_active=True),
        label="巡检组",
        widget=forms.CheckboxSelectMultiple,
        required=False
    )

    class Meta(DjangoUserCreationForm.Meta):
        fields = ('username', 'password1', 'password2', 'groups', 'inspection_groups')
        
    def save(self, commit=True):
        user = super().save(commit=False)
        # Get groups from cleaned_data instead of user.groups
        groups = self.cleaned_data.get('groups', [])
        inspection_groups = self.cleaned_data.get('inspection_groups', [])
        # Check if any group is superadmin or admin
        is_superadmin = any(group.name == 'superadmin' for group in groups)
        is_admin = any(group.name == 'admin' for group in groups)
        # Set is_staff and is_superuser based on groups
        if is_superadmin:
            user.is_staff = True
            user.is_superuser = True
        elif is_admin:
            user.is_staff = True
            user.is_superuser = False
        else:
            user.is_staff = False
            user.is_superuser = False
        if commit:
            user.save()
            # Now save the groups
            user.groups.set(groups)
            user.inspection_groups.set(inspection_groups)
        return user

class UserChangeForm(DjangoUserChangeForm):
    def __init__(self, *args, **kwargs):
        current_user = kwargs.pop('current_user', None)
        super().__init__(*args, **kwargs)
        
        # Filter groups based on current user's permissions
        if current_user and current_user.groups.filter(name='admin').exists() and not current_user.groups.filter(name='superadmin').exists():
            # Admin users cannot create superadmin users
            self.fields['groups'].queryset = Group.objects.exclude(name='superadmin')
        
        # Add password fields
        self.fields['password1'] = forms.CharField(
            label="新密码",
            widget=forms.PasswordInput(attrs={'class': 'form-control'}),
            required=False
        )
        self.fields['password2'] = forms.CharField(
            label="确认新密码",
            widget=forms.PasswordInput(attrs={'class': 'form-control'}),
            required=False
        )
    
    groups = forms.ModelMultipleChoiceField(
        queryset=Group.objects.all(),
        label="权限组",
        widget=forms.CheckboxSelectMultiple,
        required=True
    )
    
    inspection_groups = forms.ModelMultipleChoiceField(
        queryset=InspectionGroup.objects.filter(is_active=True),
        label="巡检组",
        widget=forms.CheckboxSelectMultiple,
        required=False
    )

    class Meta(DjangoUserChangeForm.Meta):
        fields = ('username', 'groups', 'inspection_groups')
        
    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')
        
        if password1 or password2:
            if password1 != password2:
                raise forms.ValidationError("两次输入的密码不一致")
        
        return cleaned_data
        
    def save(self, commit=True):
        user = super().save(commit=False)
        # Get groups from cleaned_data instead of user.groups
        groups = self.cleaned_data.get('groups', [])
        inspection_groups = self.cleaned_data.get('inspection_groups', [])
        # Check if any group is superadmin or admin
        is_superadmin = any(group.name == 'superadmin' for group in groups)
        is_admin = any(group.name == 'admin' for group in groups)
        # Set is_staff and is_superuser based on groups
        if is_superadmin:
            user.is_staff = True
            user.is_superuser = True
        elif is_admin:
            user.is_staff = True
            user.is_superuser = False
        else:
            user.is_staff = False
            user.is_superuser = False
        
        # Update password if provided
        password1 = self.cleaned_data.get('password1')
        if password1:
            user.set_password(password1)
        
        if commit:
            user.save()
            # Now save the groups
            user.groups.set(groups)
            user.inspection_groups.set(inspection_groups)
        return user
