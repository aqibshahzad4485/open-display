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
            # We forward host port 6100 to device port 6100
            # Note: The request asks for Android -> Linux.
            # If Linux acts as Server (listening on 6100), Android is Client.
            # We need Android to be able to connect to Host.
            # 'adb reverse tcp:6100 tcp:6100' allows Android to connect to localhost:6100 -> Host:6100
            
            # Wait, 'adb forward' maps HostPort -> DevicePort. Used when Host connects to Device Client.
            # 'adb reverse' maps DevicePort -> HostPort. Used when Device connects to Host Server.
            # Our architecture: Linux is Server (streamer.py listens). Android is Client.
            # So we need 'adb reverse'.
            
            cmd = ["adb", "-s", device, "reverse", f"tcp:{self.port}", f"tcp:{self.port}"]
            try:
                subprocess.run(cmd, check=True)
                logger.info(f"Reverse forwarding set up for {device}")
                return True
            except subprocess.CalledProcessError as e:
                logger.error(f"Failed to reverse forward for {device}: {e}")
        return False

    def launch_app(self, package_name="com.opendisplay.client", activity=".MainActivity", serial=None):
        target_devices = [serial] if serial else self.get_devices()
        for device in target_devices:
            cmd = ["adb", "-s", device, "shell", "am", "start", "-n", f"{package_name}/{activity}"]
            try:
                subprocess.run(cmd, check=True)
                logger.info(f"Launched app on {device}")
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
