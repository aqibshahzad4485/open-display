import subprocess
import re
import logging

logger = logging.getLogger("VirtualDisplay")

class DisplayManager:
    def __init__(self):
        pass

    def get_connected_outputs(self):
        try:
            res = subprocess.run(["xrandr"], capture_output=True, text=True)
            outputs = []
            for line in res.stdout.splitlines():
                if " connected" in line:
                    parts = line.split(" ")
                    outputs.append(parts[0])
            return outputs
        except FileNotFoundError:
            # Wayland native (no xwayland)? xrandr might not work or behave differently.
            # In purely Wayland, we can't control outputs this way easily.
            return []

    def create_virtual_output(self, width, height, name="VIRTUAL1"):
        # This is strictly for X11 or XWayland if supported
        # Calculations for modeline using cvt
        try:
            cvt_res = subprocess.run(["cvt", str(width), str(height), "60"], capture_output=True, text=True)
            # Example output: Modeline "1920x1080_60.00"  173.00  1920 ...
            modeline_line = [l for l in cvt_res.stdout.splitlines() if "Modeline" in l][0]
            modeline = modeline_line.replace("Modeline ", "").strip()
            mode_name = modeline.split(" ")[0].replace('"', '')
            
            # xrandr --newmode ...
            subprocess.run(["xrandr", "--newmode"] + modeline.split(" "), check=False) # Ignore if exists
            
            # xrandr --addmode VIRTUAL1 ...
            subprocess.run(["xrandr", "--addmode", name, mode_name], check=True)
            
            # xrandr --output VIRTUAL1 --mode ... --right-of Primary
            primary = self.get_primary_output()
            cmd = ["xrandr", "--output", name, "--mode", mode_name, "--enable"]
            if primary:
                cmd += ["--right-of", primary]
                
            subprocess.run(cmd, check=True)
            return True
        except Exception as e:
            logger.error(f"Failed to create virtual display: {e}")
            return False

    def get_primary_output(self):
        try:
            res = subprocess.run(["xrandr"], capture_output=True, text=True)
            for line in res.stdout.splitlines():
                if " primary" in line:
                    return line.split(" ")[0]
            # Fallback
            outputs = self.get_connected_outputs()
            return outputs[0] if outputs else None
        except:
            return None
