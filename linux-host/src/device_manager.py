import subprocess
import logging
import time

logger = logging.getLogger("ADBManager")

class ADBManager:
    def __init__(self, port=6100):
        self.port = port
        self.connected_devices = []

    def check_adb_installed(self):
        try:
            subprocess.run(["adb", "version"], check=True, stdout=subprocess.DEVNULL)
            return True
        except (FileNotFoundError, subprocess.CalledProcessError):
            return False

    def get_devices(self):
        """Returns a list of device serials."""
        try:
            result = subprocess.run(["adb", "devices"], capture_output=True, text=True)
            lines = result.stdout.strip().split("\n")[1:]
            devices = []
            for line in lines:
                if "\tdevice" in line:
                    devices.append(line.split("\t")[0])
            self.connected_devices = devices
            return devices
        except Exception as e:
            logger.error(f"Error getting devices: {e}")
            return []

    def setup_reverse_forwarding(self, serial=None):
        """Sets up adb forwarding for the specified device or all devices."""
        target_devices = [serial] if serial else self.get_devices()
        
        for device in target_devices:
            # Android app always connects to localhost:6100
            # But we map it to whatever port the server is using on the host
            # Command: adb reverse tcp:<android_port> tcp:<host_port>
            
            cmd = ["adb", "-s", device, "reverse", "tcp:6100", f"tcp:{self.port}"]
            try:
                subprocess.run(cmd, check=True)
                logger.info(f"Reverse forwarding set up for {device}: Android 6100 -> Host {self.port}")
                return True
            except subprocess.CalledProcessError as e:
                logger.error(f"Failed to reverse forward for {device}: {e}")
        return False

    def launch_app(self, package_name="com.opendisplay.client", activity=".MainActivity", serial=None, extras=None):
        target_devices = [serial] if serial else self.get_devices()
        
        # Build base command
        base_cmd = ["adb", "-s", "DEVICE_SERIAL", "shell", "am", "start", "-n", f"{package_name}/{activity}"]
        
        # Add extras if provided
        if extras:
            for key, value in extras.items():
                if isinstance(value, bool):
                    base_cmd.extend(["--ez", key, str(value).lower()])
                elif isinstance(value, int):
                    base_cmd.extend(["--ei", key, str(value)])
                else:
                    base_cmd.extend(["--es", key, str(value)])
        
        for device in target_devices:
            # Replace placeholder with actual serial
            cmd = [c.replace("DEVICE_SERIAL", device) if c == "DEVICE_SERIAL" else c for c in base_cmd]
            
            try:
                subprocess.run(cmd, check=True)
                logger.info(f"Launched app on {device} with extras: {extras}")
            except subprocess.CalledProcessError:
                logger.error(f"Failed to launch app on {device}")

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mgr = ADBManager()
    devices = mgr.get_devices()
    print("Devices:", devices)
    if devices:
        mgr.setup_reverse_forwarding()
        # mgr.launch_app() # Commented out until app is real
