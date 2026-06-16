import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import Device

# Test QR code generation logic
print("Testing QR code generation logic...")
devices = Device.objects.all()

for device in devices[:5]:  # Test first 5 devices
    print(f"Device: {device.name} ({device.code})")
    
    # Simulate QR code generation
    base_url = "https://gab-aspirate-corned.ngrok-free.dev"
    qr_data = f"{base_url}/devices/{device.code}/fault_report/"
    print(f"Expected QR code content: {qr_data}")
    print(f"Is full URL: {qr_data.startswith('http')}")
    print(f"URL length: {len(qr_data)}")
    
    # Check if QR code file exists
    if device.qr_code:
        print(f"QR code file: {device.qr_code.name}")
        print(f"QR code URL: {device.qr_code.url}")
    else:
        print("No QR code file")
    
    print("-" * 50)

print("QR code generation logic testing completed!")