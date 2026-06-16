from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from core.models import Device, InspectionTask, InspectionRecord, FaultReport, AuditLog, Category, Profile

class Command(BaseCommand):
    help = 'Creates default user groups and assigns permissions'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Creating default user groups and assigning permissions...'))

        # Get all content types
        content_types = {
            'device': ContentType.objects.get_for_model(Device),
            'inspectiontask': ContentType.objects.get_for_model(InspectionTask),
            'inspectionrecord': ContentType.objects.get_for_model(InspectionRecord),
            'faultreport': ContentType.objects.get_for_model(FaultReport),
            'auditlog': ContentType.objects.get_for_model(AuditLog),
            'category': ContentType.objects.get_for_model(Category),
            'profile': ContentType.objects.get_for_model(Profile),
        }

        # --- Superadmin Group ---
        superadmin_group, created = Group.objects.get_or_create(name='superadmin')
        if created:
            self.stdout.write(self.style.SUCCESS('Created group: superadmin'))
        
        # Assign all permissions to Superadmin group
        superadmin_group.permissions.set(Permission.objects.all())
        self.stdout.write(self.style.SUCCESS('Assigned all permissions to superadmin group.'))

        # --- Admin Group ---
        admin_group, created = Group.objects.get_or_create(name='admin')
        if created:
            self.stdout.write(self.style.SUCCESS('Created group: admin'))
        
        # Assign all permissions to Admin group
        admin_group.permissions.set(Permission.objects.all())
        self.stdout.write(self.style.SUCCESS('Assigned all permissions to admin group.'))

        # --- Inspector Group ---
        inspector_group, created = Group.objects.get_or_create(name='inspector')
        if created:
            self.stdout.write(self.style.SUCCESS('Created group: inspector'))
        
        inspector_permissions = []
        # Can add/change InspectionRecord
        inspector_permissions.append(Permission.objects.get(codename='add_inspectionrecord', content_type=content_types['inspectionrecord']))
        inspector_permissions.append(Permission.objects.get(codename='change_inspectionrecord', content_type=content_types['inspectionrecord']))
        # Can view Device, InspectionTask, FaultReport
        inspector_permissions.append(Permission.objects.get(codename='view_device', content_type=content_types['device']))
        inspector_permissions.append(Permission.objects.get(codename='view_inspectiontask', content_type=content_types['inspectiontask']))
        inspector_permissions.append(Permission.objects.get(codename='view_faultreport', content_type=content_types['faultreport']))
        # Can add FaultReport
        inspector_permissions.append(Permission.objects.get(codename='add_faultreport', content_type=content_types['faultreport']))

        inspector_group.permissions.set(inspector_permissions)
        self.stdout.write(self.style.SUCCESS('Assigned specific permissions to inspector group.'))

        # --- Guest Group ---
        guest_group, created = Group.objects.get_or_create(name='guest')
        if created:
            self.stdout.write(self.style.SUCCESS('Created group: guest'))
        
        guest_permissions = []
        # Can view Device, InspectionTask, FaultReport
        guest_permissions.append(Permission.objects.get(codename='view_device', content_type=content_types['device']))
        guest_permissions.append(Permission.objects.get(codename='view_inspectiontask', content_type=content_types['inspectiontask']))
        guest_permissions.append(Permission.objects.get(codename='view_faultreport', content_type=content_types['faultreport']))

        guest_group.permissions.set(guest_permissions)
        self.stdout.write(self.style.SUCCESS('Assigned specific permissions to guest group.'))

        self.stdout.write(self.style.SUCCESS('Successfully set up user groups and permissions.'))
