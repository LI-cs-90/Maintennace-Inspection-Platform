import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import Device
from PIL import Image
import io
from pyzbar.pyzbar import decode

# Test QR code content
print("Testing QR code content...")
devices = Device.objects.all()

for device in devices[:5]:  # Test first 5 devices
    print(f"Device: {device.name} ({device.code})")
    
    if device.qr_code:
        # Read the QR code image
        qr_image_path = device.qr_code.path
        print(f"QR code path: {qr_image_path}")
        
        try:
            # Open and decode the QR code
            img = Image.open(qr_image_path)
            decoded_objects = decode(img)
            
            if decoded_objects:
                for obj in decoded_objects:
                    qr_content = obj.data.decode('utf-8')
                    print(f"QR code content: {qr_content}")
                    print(f"Is full URL: {qr_content.startswith('http')}")
            else:
                print("No QR code detected in image")
        except Exception as e:
            print(f"Error decoding QR code: {e}")
    else:
        print("No QR code")
    
    print("-" * 50)

print("QR code content testing completed!")