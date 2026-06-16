from django.urls import path
from . import views

urlpatterns = [
    path('', views.DashboardView.as_view(), name='dashboard'),
    
    # Device management
    path('devices/', views.DeviceListView.as_view(), name='device_list'),
    path('devices/add/', views.DeviceCreateView.as_view(), name='device_add'),
    path('devices/import/', views.DeviceImportView.as_view(), name='device_import'),
    path('devices/<int:pk>/edit/', views.DeviceUpdateView.as_view(), name='device_edit'),
    path('devices/<int:pk>/', views.DeviceDetailView.as_view(), name='device_detail'),
    path('devices/<str:device_code>/inspect_qr/', views.DeviceInspectQRView.as_view(), name='device_inspect_qr'),
    path('devices/<str:device_code>/fault_report/', views.DeviceFaultReportQRView.as_view(), name='device_fault_report_qr'),
    
    # Task management
    path('tasks/', views.TaskListView.as_view(), name='task_list'),
    path('tasks/add/', views.TaskCreateView.as_view(), name='task_add'),
    path('tasks/<int:pk>/edit/', views.TaskUpdateView.as_view(), name='task_edit'),
    path('tasks/<int:pk>/cancel/', views.TaskCancelView.as_view(), name='task_cancel'),
    path('tasks/<int:pk>/cancel/reason/', views.TaskCancelReasonView.as_view(), name='task_cancel_reason'),
    path('tasks/<int:pk>/inspect/', views.InspectionRecordCreateView.as_view(), name='task_inspect'),
    
    # Fault management
    path('faults/', views.FaultListView.as_view(), name='fault_list'),
    path('faults/add/', views.FaultReportCreateView.as_view(), name='fault_add'),
    path('faults/<int:pk>/resolve/', views.FaultResolveView.as_view(), name='fault_resolve'),
    
    # Reports
    path('reports/export/', views.export_report, name='export_report'),
    path('tasks/export/', views.export_tasks, name='export_tasks'),
    path('faults/export/', views.export_faults, name='export_faults'),
    path('test-has-group/', views.test_has_group, name='test_has_group'),
    
    # User management
    path('users/', views.UserListView.as_view(), name='user_list'),
    path('users/add/', views.UserCreateView.as_view(), name='user_add'),
    path('users/<int:pk>/edit/', views.UserUpdateView.as_view(), name='user_edit'),
    path('users/<int:pk>/delete/', views.UserDeleteView.as_view(), name='user_delete'),
    
    # Shift management
    path('shifts/', views.ShiftListView.as_view(), name='shift_list'),
    path('shifts/add/', views.ShiftCreateView.as_view(), name='shift_add'),
    path('shifts/<int:pk>/edit/', views.ShiftUpdateView.as_view(), name='shift_edit'),
    path('shifts/<int:pk>/delete/', views.ShiftDeleteView.as_view(), name='shift_delete'),
    
    # Inspection Group management
    path('groups/', views.InspectionGroupListView.as_view(), name='group_list'),
    path('groups/add/', views.InspectionGroupCreateView.as_view(), name='group_add'),
    path('groups/<int:pk>/edit/', views.InspectionGroupUpdateView.as_view(), name='group_edit'),
    path('groups/<int:pk>/delete/', views.InspectionGroupDeleteView.as_view(), name='group_delete'),
    
    # Inspection Item management
    path('inspection-items/', views.InspectionItemListView.as_view(), name='inspection_item_list'),
    path('inspection-items/add/', views.InspectionItemCreateView.as_view(), name='inspection_item_add'),
    path('inspection-items/<int:pk>/edit/', views.InspectionItemUpdateView.as_view(), name='inspection_item_edit'),
    path('inspection-items/<int:pk>/delete/', views.InspectionItemDeleteView.as_view(), name='inspection_item_delete'),
    
    # Inspection Record detail
    path('inspection-records/<int:pk>/', views.InspectionRecordDetailView.as_view(), name='inspection_record_detail'),
]
