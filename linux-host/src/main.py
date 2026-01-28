import sys
import gi
import logging
import threading

gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib, Gio

from streamer import VideoStreamer
from device_manager import ADBManager
from virtual_display_manager import VirtualDisplayManager
from device_connection_manager import DeviceConnectionManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("OpenDisplayGUI")

class DeviceRow(Gtk.Box):
    """A row representing a single Android device"""
    
    def __init__(self, serial, device_info, on_connect, on_disconnect, on_mode_changed):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.set_margin_top(10)
        self.set_margin_bottom(10)
        self.set_margin_start(10)
        self.set_margin_end(10)
        
        self.serial = serial
        self.device_info = device_info
        self.on_connect_callback = on_connect
        self.on_disconnect_callback = on_disconnect
        self.on_mode_changed_callback = on_mode_changed
        
        # Create UI elements
        self.create_ui()
    
    def create_ui(self):
        # Device name and model
        name_label = Gtk.Label()
        name_label.set_markup(f"<b>📱 {self.device_info.manufacturer} {self.device_info.model}</b>")
        name_label.set_xalign(0)
        self.append(name_label)
        
        # Serial number
        serial_label = Gtk.Label(label=f"Serial: {self.serial}")
        serial_label.set_xalign(0)
        serial_label.add_css_class("dim-label")
        self.append(serial_label)
        
        # Resolution
        res_label = Gtk.Label(label=f"Resolution: {self.device_info.width}x{self.device_info.height}")
        res_label.set_xalign(0)
        res_label.add_css_class("dim-label")
        self.append(res_label)
        
        # Status
        self.status_label = Gtk.Label(label="Status: ⚪ Disconnected")
        self.status_label.set_xalign(0)
        self.append(self.status_label)
        
        # Mode selection
        mode_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        mode_label = Gtk.Label(label="Mode:")
        mode_box.append(mode_label)
        
        self.mirror_radio = Gtk.CheckButton(label="Mirror")
        self.mirror_radio.set_active(True)
        mode_box.append(self.mirror_radio)
        
        self.extend_radio = Gtk.CheckButton(label="Extend")
        self.extend_radio.set_group(self.mirror_radio)
        self.extend_radio.connect("toggled", self.on_mode_toggled)
        mode_box.append(self.extend_radio)
        
        self.append(mode_box)
        
        # Connect/Disconnect button
        self.action_button = Gtk.Button(label="Connect")
        self.action_button.add_css_class("suggested-action")
        self.action_button.connect("clicked", self.on_action_clicked)
        self.append(self.action_button)
        
        # Add separator
        separator = Gtk.Separator()
        self.append(separator)
    
    def on_mode_toggled(self, button):
        if self.extend_radio.get_active():
            self.on_mode_changed_callback(self.serial, 'extend')
        else:
            self.on_mode_changed_callback(self.serial, 'mirror')
    
    def on_action_clicked(self, button):
        if self.device_info.connected:
            self.on_disconnect_callback(self.serial)
        else:
            mode = 'extend' if self.extend_radio.get_active() else 'mirror'
            self.on_connect_callback(self.serial, mode)
    
    def update_status(self, connected, mode='mirror'):
        if connected:
            self.status_label.set_label(f"Status: 🟢 Connected ({mode.capitalize()})")
            self.action_button.set_label("Disconnect")
            self.action_button.remove_css_class("suggested-action")
            self.action_button.add_css_class("destructive-action")
            self.mirror_radio.set_sensitive(False)
            self.extend_radio.set_sensitive(False)
        else:
            self.status_label.set_label("Status: ⚪ Disconnected")
            self.action_button.set_label("Connect")
            self.action_button.remove_css_class("destructive-action")
            self.action_button.add_css_class("suggested-action")
            self.mirror_radio.set_sensitive(True)
            self.extend_radio.set_sensitive(True)

class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app)
        self.set_title("OpenDisplay")
        self.set_default_size(500, 600)

        self.streamer = VideoStreamer()
        self.adb = ADBManager()
        self.virtual_display = VirtualDisplayManager()
        self.device_manager = DeviceConnectionManager()
        
        self.device_rows = {}  # serial -> DeviceRow
        
        # Set callback for when device info is received
        self.streamer.set_device_info_callback(self.on_device_info_received)
        self.streamer.set_client_disconnected_callback(self.on_client_disconnected)
        
        # Layout
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        vbox.set_margin_top(20)
        vbox.set_margin_bottom(20)
        vbox.set_margin_start(20)
        vbox.set_margin_end(20)
        self.set_child(vbox)

        # Title
        # Logo/Title
        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        header_box.set_halign(Gtk.Align.CENTER)
        
        # Try to load icon
        try:
            import os
            if os.path.exists("icon.jpg"):
                # Load image, scale it
                from gi.repository import GdkPixbuf
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale("icon.jpg", 64, 64, True)
                image = Gtk.Image.new_from_pixbuf(pixbuf)
                header_box.append(image)
        except Exception as e:
            logger.warning(f"Failed to load icon: {e}")

        # Title
        title_label = Gtk.Label()
        title_label.set_markup("<big><b>OpenDisplay</b></big>")
        header_box.append(title_label)
        vbox.append(header_box)

        # Status Label
        self.status_label = Gtk.Label(label="Service: ⚪ Initializing...")
        self.status_label.add_css_class("dim-label")
        vbox.append(self.status_label)

        # Devices section
        devices_label = Gtk.Label(label="Detected Devices:")
        devices_label.set_xalign(0)
        devices_label.set_margin_top(10)
        vbox.append(devices_label)

        # Scrolled window for device list
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        
        self.device_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        scrolled.set_child(self.device_list_box)
        vbox.append(scrolled)

        # Refresh button
        refresh_btn = Gtk.Button(label="Refresh Devices")
        refresh_btn.connect("clicked", self.on_refresh_clicked)
        vbox.append(refresh_btn)

        # Start server in background
        self.start_background_server()
        
        # Initial device refresh
        self.on_refresh_clicked(None)
        
        # Check dependencies
        self.check_dependencies()
        
        # Poll for devices every 3 seconds
        GLib.timeout_add_seconds(3, self.poll_devices)

    def check_dependencies(self):
        """Check for required dependencies"""
        # Check ADB
        import shutil
        import subprocess
        
        if not shutil.which('adb'):
            self.show_error_dialog("Missing Dependency", "ADB (Android Debug Bridge) is not installed.\nPlease install it via: sudo apt install adb")
            return

        # Check dummy driver
        try:
            result = subprocess.run(['dpkg', '-l', 'xserver-xorg-video-dummy'], capture_output=True, text=True)
            if 'ii' not in result.stdout:
                logger.warning("xserver-xorg-video-dummy not found via dpkg")
                # We show a warning but let it proceed as it might be installed differently or not strictly needed for mirror mode
                # For extend mode it is needed though.
                dialog = Gtk.MessageDialog(
                    transient_for=self,
                    modal=True,
                    message_type=Gtk.MessageType.WARNING,
                    buttons=Gtk.ButtonsType.OK,
                    text="Dependency Warning"
                )
                dialog.format_secondary_text(
                    "The 'xserver-xorg-video-dummy' package appears to be missing.\n"
                    "Extend mode requires this package to create virtual displays.\n\n"
                    "Install checks: sudo apt install xserver-xorg-video-dummy"
                )
                dialog.connect("response", lambda d, r: d.destroy())
                dialog.present()
        except Exception as e:
            logger.error(f"Failed to check dummy driver: {e}")

    def show_error_dialog(self, title, message):
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.OK,
            text=title
        )
        dialog.format_secondary_text(message)
        dialog.connect("response", lambda d, r: d.destroy())
        dialog.present()

    def start_background_server(self):
        """Start server in background automatically"""
        try:
            self.streamer.start_server()
            port = self.streamer.port
            self.status_label.set_label(f"Service: 🟢 Running")
            self.status_label.set_markup(f"Service: <span foreground='green'>Running</span>")
            logger.info(f"Background server started on port {port}")
        except Exception as e:
            self.status_label.set_markup(f"Service: <span foreground='red'>Failed</span>")
            logger.error(f"Failed to start server: {e}")

    def poll_devices(self):
        """Periodically check for new devices"""
        self.on_refresh_clicked(None)
        return True  # Continue polling

    def on_refresh_clicked(self, widget):
        devices = self.adb.get_devices()
        
        # Remove devices that are no longer connected
        current_serials = set(devices)
        for serial in list(self.device_rows.keys()):
            if serial not in current_serials:
                self.device_list_box.remove(self.device_rows[serial])
                del self.device_rows[serial]
                self.device_manager.remove_device(serial)
        
        # Add new devices
        for serial in devices:
            if serial not in self.device_rows:
                device_info = self.device_manager.add_device(serial)
                row = DeviceRow(
                    serial,
                    device_info,
                    self.on_device_connect,
                    self.on_device_disconnect,
                    self.on_device_mode_changed
                )
                self.device_rows[serial] = row
                self.device_list_box.append(row)
        
        if not devices:
            if not hasattr(self, 'no_devices_label'):
                self.no_devices_label = Gtk.Label(label="No devices found. Connect an Android device via USB.")
                self.no_devices_label.add_css_class("dim-label")
                self.device_list_box.append(self.no_devices_label)
        else:
            if hasattr(self, 'no_devices_label'):
                self.device_list_box.remove(self.no_devices_label)
                delattr(self, 'no_devices_label')

    def on_device_connect(self, serial, mode):
        """Handle device connection request"""
        logger.info(f"Connecting to device {serial} in {mode} mode")
        
        device_info = self.device_manager.get_device(serial)
        if not device_info:
            logger.error(f"Device {serial} not found")
            return
        
        # Set mode
        self.device_manager.set_device_mode(serial, mode)
        
        # Setup ADB forwarding
        self.adb.port = self.streamer.port
        self.adb.setup_reverse_forwarding(serial)
        
        # Launch app on device with connection parameters
        extras = {
            "autoconnect": True,
            "mode": mode
        }
        self.adb.launch_app(serial=serial, extras=extras)
        
        # Handle extend mode
        if mode == 'extend':
            # Create virtual display matching device resolution
            self.virtual_display.width = device_info.width
            self.virtual_display.height = device_info.height
            
            if self.virtual_display.enable_extend_mode():
                geometry = self.virtual_display.get_virtual_display_geometry()
                if geometry:
                    self.streamer.set_extend_mode(True, geometry)
                    device_info.virtual_display_name = self.virtual_display.virtual_monitor_name
                else:
                    logger.error("Could not get virtual display geometry")
                    return
            else:
                logger.error("Could not create virtual display")
                return
        else:
            # Mirror mode
            self.streamer.set_extend_mode(False, None)
        
        # Mark as connected
        self.device_manager.set_device_connected(serial, True)
        self.device_rows[serial].update_status(True, mode)
        
        logger.info(f"Device {serial} connected in {mode} mode")

    def on_device_disconnect(self, serial):
        """Handle device disconnection request"""
        logger.info(f"Disconnecting device {serial}")
        
        device_info = self.device_manager.get_device(serial)
        if not device_info:
            return
        
        # Disable virtual display if it was created
        if device_info.virtual_display_name and self.virtual_display.is_enabled:
            self.virtual_display.disable_extend_mode()
        
        # Mark as disconnected
        self.device_manager.set_device_connected(serial, False)
        self.device_rows[serial].update_status(False)
        
        logger.info(f"Device {serial} disconnected")
    
    def update_device_ui_state(self, serial, mode, connected):
        """Update UI state for a device (called via GLib.idle_add)"""
        if serial in self.device_rows:
            self.device_rows[serial].update_status(connected, mode)
            
            # Update radio buttons if needed
            row = self.device_rows[serial]
            if mode == 'extend' and not row.extend_radio.get_active():
                row.extend_radio.set_active(True)
            elif mode == 'mirror' and not row.mirror_radio.get_active():
                row.mirror_radio.set_active(True)
        return False

    def on_client_disconnected(self, device_data):
        """Handle client disconnection"""
        # We need to find which device this was
        # For now, since we only support one active stream really, we can look for the connected one
        # or match metadata matches
        
        logger.info(f"Client disconnected: {device_data}")
        
        # Run on main thread
        GLib.idle_add(self.handle_disconnect_ui_update, device_data)
        
    def handle_disconnect_ui_update(self, device_data):
        d_man = device_data.get('manufacturer', '')
        d_mod = device_data.get('model', '')
        
        # Find serial matching this device
        matched_serial = None
        for serial, device in self.device_manager.get_all_devices().items():
            if device.manufacturer == d_man and device.model == d_mod:
                matched_serial = serial
                break
        
        if matched_serial:
             self.on_device_disconnect(matched_serial)
        else:
             # Fallback: disconnect all connected devices
             for serial, device_conn in self.device_manager.devices.items():
                 if device_conn.connected:
                     self.on_device_disconnect(serial)

    def on_device_info_received(self, client_ip, device_data):
        """Called when device info is received from a client"""
        logger.info(f"Received device info from {client_ip}: {device_data}")
        
        # Find match in existing devices
        matched_serial = None
        for serial, device in self.device_manager.get_all_devices().items():
            # Match by manufacturer and model if available
            # Note: This is a basic match. Ideally we'd validte serials.
            d_man = device_data.get('manufacturer', '')
            d_mod = device_data.get('model', '')
            if device.manufacturer == d_man and device.model == d_mod:
                matched_serial = serial
                break
        
        # If no strict match but only one device connected, assume it's that one
        if not matched_serial and len(self.device_manager.get_all_devices()) == 1:
            matched_serial = list(self.device_manager.get_all_devices().keys())[0]

        if matched_serial:
            logger.info(f"Matched device info to serial {matched_serial}")
            mode = device_data.get('mode', 'mirror')
            
            # Update device info
            self.device_manager.update_device_info(matched_serial, device_data)
            self.device_manager.set_device_connected(matched_serial, True)
            self.device_manager.set_device_mode(matched_serial, mode)
            
            # Update UI (thread safe)
            GLib.idle_add(self.update_device_ui_state, matched_serial, mode, True)
        else:
            logger.warning("Could not match device info to any connected device")

    def on_device_mode_changed(self, serial, mode):
        """Handle mode change for a device"""
        self.device_manager.set_device_mode(serial, mode)
        logger.info(f"Device {serial} mode changed to {mode}")

class OpenDisplayApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="com.opendisplay.host",
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        
    def do_activate(self):
        win = MainWindow(self)
        win.present()

if __name__ == "__main__":
    app = OpenDisplayApp()
    app.run(sys.argv)
