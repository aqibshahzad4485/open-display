import sys
import gi
import logging
import threading

gi.require_version('Gtk', '4.0')
from gi.repository import Gtk, GLib, Gdk

from streamer import VideoStreamer
from device_manager import ADBManager
# from virtual_display import DisplayManager # Optional dependency

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("OpenDisplayGUI")

class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app)
        self.set_title("OpenDisplay Host")
        self.set_default_size(400, 300)

        self.streamer_thread = None
        self.streamer = VideoStreamer()
        self.adb = ADBManager()
        
        # Layout
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        vbox.set_margin_top(20)
        vbox.set_margin_bottom(20)
        vbox.set_margin_start(20)
        vbox.set_margin_end(20)
        self.set_child(vbox)

        # Status Label
        self.status_label = Gtk.Label(label="Status: Idle")
        vbox.append(self.status_label)

        # Device List
        self.device_list_store = Gtk.StringList()
        self.device_dropdown = Gtk.DropDown(model=self.device_list_store)
        vbox.append(Gtk.Label(label="Select Android Device:"))
        vbox.append(self.device_dropdown)

        refresh_btn = Gtk.Button(label="Refresh Devices")
        refresh_btn.connect("clicked", self.on_refresh_clicked)
        vbox.append(refresh_btn)

        # Mode Selection
        self.mode_switch = Gtk.Switch()
        self.mode_switch.set_active(False) # False = Mirror, True = Extend
        hbox_mode = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hbox_mode.append(Gtk.Label(label="Mirror"))
        hbox_mode.append(self.mode_switch)
        hbox_mode.append(Gtk.Label(label="Extend (Experimental)"))
        hbox_mode.set_halign(Gtk.Align.CENTER)
        vbox.append(hbox_mode)

        # Start/Stop Buttons
        self.start_btn = Gtk.Button(label="Start Server")
        self.start_btn.connect("clicked", self.on_start_clicked)
        self.start_btn.add_css_class("suggested-action")
        vbox.append(self.start_btn)

        self.stop_btn = Gtk.Button(label="Stop Server")
        self.stop_btn.connect("clicked", self.on_stop_clicked)
        self.stop_btn.set_sensitive(False)
        self.stop_btn.add_css_class("destructive-action")
        vbox.append(self.stop_btn)

        self.on_refresh_clicked(None)

    def on_refresh_clicked(self, widget):
        devices = self.adb.get_devices()
        # Gtk.StringList doesn't clear easily in 4.0 bindings sometimes, rebuilding
        new_store = Gtk.StringList()
        if devices:
            for d in devices:
                new_store.append(d)
        else:
            new_store.append("No devices found")
        
        self.device_dropdown.set_model(new_store)
        
    def on_start_clicked(self, widget):
        # 1. Setup ADB
        selected_item = self.device_dropdown.get_selected_item()
        if selected_item:
             # StringObject vs plain string wrapper
             pass
             
        # Just auto-setup for all for now or current selection
        self.adb.setup_reverse_forwarding()
        
        # 2. Start Streamer
        try:
            self.streamer.start_server()
            self.status_label.set_text("Status: Running (Waiting for Client)")
            self.start_btn.set_sensitive(False)
            self.stop_btn.set_sensitive(True)
        except Exception as e:
            self.status_label.set_text(f"Error: {e}")

    def on_stop_clicked(self, widget):
        self.streamer.stop()
        self.status_label.set_text("Status: Stopped")
        self.start_btn.set_sensitive(True)
        self.stop_btn.set_sensitive(False)

class OpenDisplayApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="com.opendisplay.host",
                         flags=gio.ApplicationFlags.FLAGS_NONE)
        
    def do_activate(self):
        win = MainWindow(self)
        win.present()

if __name__ == "__main__":
    # Import gio here to avoid global namespace pollution if possible, 
    # but Gtk.Application needs it.
    from gi.repository import Gio as gio
    app = OpenDisplayApp()
    app.run(sys.argv)
