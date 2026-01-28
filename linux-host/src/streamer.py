import sys
import gi
import logging
import threading
import socket
import struct
import json
import time

gi.require_version('Gst', '1.0')
from gi.repository import Gst, GLib

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("OpenDisplayStreamer")

class VideoStreamer:
    def __init__(self, port=6100, width=1920, height=1080, fps=60, bitrate=5000):
        Gst.init(None)
        self.port = port
        self.width = width
        self.height = height
        self.fps = fps
        self.bitrate = bitrate
        self.pipeline = None
        self.loop = GLib.MainLoop()
        self.server_socket = None
        self.client_socket = None
        self.running = False
        
        # Extend mode support
        self.extend_mode = False
        self.virtual_geometry = None  # (x, y, width, height)
        
        # Device info from client
        self.device_info = None
        self.device_info_callback = None  # Callback when device info received
        self.client_disconnected_callback = None # Callback when client disconnects
        
        self._server_thread = None
    
    def set_device_info_callback(self, callback):
        """Set callback to be called when device info is received"""
        self.device_info_callback = callback

    def set_client_disconnected_callback(self, callback):
        """Set callback to be called when client disconnects"""
        self.client_disconnected_callback = callback

    def _build_pipeline_string(self):
        # Encoder settings:
        encoder = f"x264enc tune=zerolatency speed-preset=ultrafast bitrate={self.bitrate} key-int-max=30"
        
        # Build ximagesrc with optional region capture for extend mode
        if self.extend_mode and self.virtual_geometry:
            x, y, width, height = self.virtual_geometry
            # Capture only the virtual display region
            ximagesrc = f"ximagesrc startx={x} starty={y} endx={x+width} endy={y+height} use-damage=0"
            logger.info(f"Extend mode: Capturing region {x},{y} {width}x{height}")
        else:
            # Mirror mode: Capture entire screen
            ximagesrc = "ximagesrc use-damage=0"
        
        pipeline_str = (
            f"{ximagesrc} ! "
            f"video/x-raw,framerate={self.fps}/1 ! "
            f"videoconvert ! "
            f"queue max-size-buffers=1 leaky=downstream ! "
            f"{encoder} ! "
            f"video/x-h264,stream-format=byte-stream,profile=high,alignment=au ! "
            f"appsink name=sink emit-signals=true sync=false drop=true"
        )
        return pipeline_str

    def start_server(self):
        # Try ports 6100-6110 until we find one available
        for port_attempt in range(self.port, self.port + 10):
            try:
                self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                self.server_socket.bind(('0.0.0.0', port_attempt))
                self.server_socket.listen(1)
                self.port = port_attempt  # Update to actual port used
                logger.info(f"Listening on port {self.port}...")
                break
            except OSError as e:
                if e.errno == 98:  # Address already in use
                    logger.warning(f"Port {port_attempt} in use, trying next...")
                    if self.server_socket:
                        self.server_socket.close()
                    continue
                else:
                    raise
        else:
            raise RuntimeError("Could not find available port in range 6100-6110")
        
        self.running = True
        self._server_thread = threading.Thread(target=self._accept_clients)
        self._server_thread.start()

    def _accept_clients(self):
        while self.running:
            try:
                client, addr = self.server_socket.accept()
                logger.info(f"Client connected from {addr}")
                
                # Close previous client if exists
                if self.client_socket:
                    try:
                        self.client_socket.close()
                    except:
                        pass
                
                self.client_socket = client
                
                # Receive device info as first message
                try:
                    # Read length (4 bytes)
                    length_bytes = client.recv(4)
                    if len(length_bytes) == 4:
                        info_length = struct.unpack('!I', length_bytes)[0]
                        # Read device info JSON
                        info_bytes = client.recv(info_length)
                        if len(info_bytes) == info_length:
                            self.device_info = json.loads(info_bytes.decode('utf-8'))
                            logger.info(f"Received device info: {self.device_info}")
                            
                            # Notify callback if set
                            if self.device_info_callback:
                                self.device_info_callback(addr[0], self.device_info)
                        else:
                            logger.warning("Incomplete device info received")
                    else:
                        logger.warning("Could not read device info length")
                except Exception as e:
                    logger.error(f"Error receiving device info: {e}")
                
                # Start Input Receiver
                threading.Thread(target=self._read_input_loop, daemon=True).start()
                
                self.start_streaming()
            except Exception as e:
                if self.running:
                    logger.error(f"Socket accept error: {e}")

    def start_streaming(self):
        if self.pipeline:
            self.stop_streaming()

        pipeline_str = self._build_pipeline_string()
        logger.info(f"Starting pipeline: {pipeline_str}")
        
        self.pipeline = Gst.parse_launch(pipeline_str)
        
        sink = self.pipeline.get_by_name('sink')
        sink.connect("new-sample", self._on_new_sample)
        
        self.pipeline.set_state(Gst.State.PLAYING)

    def stop_streaming(self):
        if self.pipeline:
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None
            logger.info("Pipeline stopped")
            
        if self.client_socket:
            try:
                self.client_socket.shutdown(socket.SHUT_RDWR)
            except:
                pass
            self.client_socket.close()
            self.client_socket = None
            logger.info("Client socket closed")
            
        # Notify callback
        if self.client_disconnected_callback and self.device_info:
             # We pass the device info so main can identify which device disconnected
             # But main tracks this via other means too.
             # We just need to trigger the refresh/update
             self.client_disconnected_callback(self.device_info)

    def _on_new_sample(self, sink):
        # Callback when encoder has a frame
        sample = sink.emit("pull-sample")
        if not self.client_socket:
            return Gst.FlowReturn.OK

        buf = sample.get_buffer()
        result, mapinfo = buf.map(Gst.MapFlags.READ)
        
        if result:
            try:
                # Simple Length-Prefixed Protocol: [Length (4 bytes)][Data]
                # Network byte order (Big Endian) !I
                data = mapinfo.data
                length = len(data)
                header = struct.pack('!I', length)
                self.client_socket.sendall(header + data)
            except (BrokenPipeError, ConnectionResetError):
                logger.info("Client disconnected (write error)")
                self.stop_streaming()
            finally:
                buf.unmap(mapinfo)
        
        return Gst.FlowReturn.OK

    def _read_input_loop(self):
        """Reads input events from the client (Touch/Keyboard)"""
        while self.running and self.client_socket:
            try:
                # Blocking read for header
                header = self.client_socket.recv(4)
                if not header:
                    logger.info("Client disconnected (closed)")
                    self.stop_streaming()
                    break # Connection closed
                
                length = struct.unpack('!I', header)[0]
                if length > 1024:
                    # Sanity check for input events
                    continue
                    
                data = self.client_socket.recv(length)
                if not data:
                    logger.info("Client disconnected (no data)")
                    self.stop_streaming()
                    break
                
                # Here we would parse JSON and use uinput
                # event = json.loads(data.decode('utf-8'))
                # self.input_injector.inject(event)
                
            except (ConnectionResetError, OSError):
                logger.info("Client disconnected (read error)")
                self.stop_streaming()
                break

    def set_extend_mode(self, enabled, virtual_geometry=None):
        """Enable or disable extend mode"""
        self.extend_mode = enabled
        self.virtual_geometry = virtual_geometry
        logger.info(f"Extend mode: {'enabled' if enabled else 'disabled'}")
        if enabled and virtual_geometry:
            logger.info(f"Virtual display geometry: {virtual_geometry}")

    def stop(self):
        self.running = False
        self.stop_streaming()
        if self.server_socket:
            self.server_socket.close()

if __name__ == "__main__":
    streamer = VideoStreamer()
    streamer.start_server()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        streamer.stop()
