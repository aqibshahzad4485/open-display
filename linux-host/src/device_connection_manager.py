import logging
from dataclasses import dataclass
from typing import Optional, Dict

logger = logging.getLogger("DeviceConnectionManager")

@dataclass
class DeviceInfo:
    """Information about a connected Android device"""
    serial: str
    model: str = "Unknown"
    manufacturer: str = "Unknown"
    width: int = 1920
    height: int = 1080
    density: int = 320
    connected: bool = False
    mode: str = 'mirror'  # 'mirror' or 'extend'
    virtual_display_name: Optional[str] = None

class DeviceConnectionManager:
    """Manages connections to multiple Android devices"""
    
    def __init__(self):
        self.devices: Dict[str, DeviceInfo] = {}
    
    def add_device(self, serial: str) -> DeviceInfo:
        """Add a new device or return existing"""
        if serial not in self.devices:
            self.devices[serial] = DeviceInfo(serial=serial)
            logger.info(f"Added device: {serial}")
        return self.devices[serial]
    
    def update_device_info(self, serial: str, device_data: dict):
        """Update device information from client handshake"""
        device = self.add_device(serial)
        device.model = device_data.get('model', 'Unknown')
        device.manufacturer = device_data.get('manufacturer', 'Unknown')
        device.width = device_data.get('width', 1920)
        device.height = device_data.get('height', 1080)
        device.density = device_data.get('density', 320)
        logger.info(f"Updated device {serial}: {device.model} ({device.width}x{device.height})")
    
    def set_device_connected(self, serial: str, connected: bool):
        """Mark device as connected/disconnected"""
        if serial in self.devices:
            self.devices[serial].connected = connected
            logger.info(f"Device {serial} {'connected' if connected else 'disconnected'}")
    
    def set_device_mode(self, serial: str, mode: str):
        """Set device mode (mirror/extend)"""
        if serial in self.devices:
            self.devices[serial].mode = mode
            logger.info(f"Device {serial} mode set to: {mode}")
    
    def get_device(self, serial: str) -> Optional[DeviceInfo]:
        """Get device info by serial"""
        return self.devices.get(serial)
    
    def get_all_devices(self) -> Dict[str, DeviceInfo]:
        """Get all devices"""
        return self.devices
    
    def remove_device(self, serial: str):
        """Remove a device"""
        if serial in self.devices:
            del self.devices[serial]
            logger.info(f"Removed device: {serial}")
