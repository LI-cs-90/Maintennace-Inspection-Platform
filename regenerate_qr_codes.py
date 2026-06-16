import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import Device

# Test QR code generation
print("Testing QR code generation...")
devices = Device.objects.all()

for device in devices:
    print(f"Device: {device.name} ({device.code})")
    print(f"QR code exists: {device.qr_code}")
    
    # Delete existing QR code to regenerate
    if device.qr_code:
        print(f"Deleting existing QR code: {device.qr_code.name}")
        device.qr_code.delete(save=False)
        device.qr_code = None
    
    # Save to regenerate QR code
    device.save()
    print(f"New QR code: {device.qr_code}")
    print(f"QR code URL: {device.qr_code.url if device.qr_code else 'None'}")
    print("-" * 50)

print("QR code regeneration completed!")