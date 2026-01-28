import subprocess
import os
import logging
import re

logger = logging.getLogger("VirtualDisplayManager")

class VirtualDisplayManager:
    def __init__(self, width=1920, height=1080):
        self.width = width
        self.height = height
        self.virtual_monitor_name = "VIRTUAL1"
        self.is_enabled = False
        
    def detect_display_server(self):
        """Detect if running X11 or Wayland"""
        session_type = os.environ.get('XDG_SESSION_TYPE', '').lower()
        wayland_display = os.environ.get('WAYLAND_DISPLAY', '')
        
        if 'wayland' in session_type or wayland_display:
            # Check if XWayland is available
            try:
                subprocess.run(['xrandr', '--version'], capture_output=True, check=True)
                return 'xwayland'
            except:
                return 'wayland'
        return 'x11'
    
    def check_dummy_driver(self):
        """Check if xserver-xorg-video-dummy is installed"""
        try:
            result = subprocess.run(
                ['dpkg', '-l', 'xserver-xorg-video-dummy'],
                capture_output=True,
                text=True
            )
            return 'ii' in result.stdout  # ii means installed
        except:
            return False
    
    def install_dummy_driver(self):
        """Install dummy driver with user confirmation"""
        logger.info("Dummy driver not found. Attempting to install...")
        try:
            # This will prompt for sudo password
            subprocess.run(
                ['pkexec', 'apt', 'install', '-y', 'xserver-xorg-video-dummy'],
                check=True
            )
            logger.info("Dummy driver installed successfully")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to install dummy driver: {e}")
            return False
    
    def get_primary_display_info(self):
        """Get primary display name and resolution"""
        try:
            result = subprocess.run(['xrandr'], capture_output=True, text=True)
            lines = result.stdout.splitlines()
            
            primary_name = None
            primary_width = 0
            
            for line in lines:
                if ' connected primary' in line or (' connected' in line and not primary_name):
                    parts = line.split()
                    primary_name = parts[0]
                    # Extract resolution (e.g., "1920x1080+0+0")
                    for part in parts:
                        if 'x' in part and '+' in part:
                            res = part.split('+')[0]
                            primary_width = int(res.split('x')[0])
                            break
                    if primary_name and primary_width:
                        break
            
            return primary_name, primary_width
        except Exception as e:
            logger.error(f"Failed to get primary display info: {e}")
            return None, 1920
    
    def create_virtual_display(self):
        """Create virtual display using xrandr --setmonitor"""
        display_server = self.detect_display_server()
        
        if display_server == 'wayland':
            logger.error("Pure Wayland detected. Virtual displays require X11 or XWayland.")
            return False
        
        # Check and install dummy driver if needed
        if not self.check_dummy_driver():
            logger.warning("Dummy driver not installed")
            if not self.install_dummy_driver():
                logger.error("Cannot create virtual display without dummy driver")
                return False
            logger.info("Dummy driver installed. X server restart may be required.")
        
        try:
            # Get primary display info
            primary_name, primary_width = self.get_primary_display_info()
            
            # Delete existing virtual monitor if it exists
            subprocess.run(
                ['xrandr', '--delmonitor', self.virtual_monitor_name],
                capture_output=True
            )
            
            # Create virtual monitor positioned to the right of primary
            # Format: name width/widthmm x height/heightmm+x+y output
            cmd = [
                'xrandr',
                '--setmonitor',
                f'{self.virtual_monitor_name}',
                f'{self.width}/{self.width}x{self.height}/{self.height}+{primary_width}+0',
                'none'
            ]
            
            subprocess.run(cmd, check=True)
            logger.info(f"Virtual display created: {self.virtual_monitor_name} at +{primary_width}+0")
            
            self.is_enabled = True
            return True
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to create virtual display: {e}")
            return False
    
    def remove_virtual_display(self):
        """Remove the virtual display"""
        try:
            subprocess.run(
                ['xrandr', '--delmonitor', self.virtual_monitor_name],
                check=True,
                capture_output=True
            )
            logger.info(f"Virtual display removed: {self.virtual_monitor_name}")
            self.is_enabled = False
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to remove virtual display: {e}")
            return False
    
    def get_virtual_display_geometry(self):
        """Get the geometry (x, y, width, height) of the virtual display"""
        try:
            result = subprocess.run(['xrandr', '--listmonitors'], capture_output=True, text=True)
            for line in result.stdout.splitlines():
                if self.virtual_monitor_name in line:
                    # Format: " 1: +VIRTUAL1 1920/1920x1080/1080+1920+0  none"
                    match = re.search(r'(\d+)/\d+x(\d+)/\d+\+(\d+)\+(\d+)', line)
                    if match:
                        width = int(match.group(1))
                        height = int(match.group(2))
                        x = int(match.group(3))
                        y = int(match.group(4))
                        return (x, y, width, height)
            return None
        except Exception as e:
            logger.error(f"Failed to get virtual display geometry: {e}")
            return None
    
    def enable_extend_mode(self):
        """Enable extend mode by creating virtual display"""
        return self.create_virtual_display()
    
    def disable_extend_mode(self):
        """Disable extend mode by removing virtual display"""
        return self.remove_virtual_display()
