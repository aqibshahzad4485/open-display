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
        
        self._server_thread = None

    def _build_pipeline_string(self):
        # Encoder settings:
        encoder = f"x264enc tune=zerolatency speed-preset=ultrafast bitrate={self.bitrate} key-int-max=30"
        
        # SWITCH to ximagesrc (X11 Capture) to avoid permission popup issues for now.
        # use-damage=0: Capture everything (no damage tracking issues)
        pipeline_str = (
            f"ximagesrc use-damage=0 ! "
            f"video/x-raw,framerate={self.fps}/1 ! "
            f"videoconvert ! "
            f"queue max-size-buffers=1 leaky=downstream ! "
            f"{encoder} ! "
            f"video/x-h264,stream-format=byte-stream,profile=high,alignment=au ! "
            f"appsink name=sink emit-signals=true sync=false drop=true"
        )
        return pipeline_str

    def start_server(self):
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind(('0.0.0.0', self.port))
        self.server_socket.listen(1)
        logger.info(f"Listening on port {self.port}...")
        
        self.running = True
        self._server_thread = threading.Thread(target=self._accept_clients)
        self._server_thread.start()

    def _accept_clients(self):
        while self.running:
            try:
                client, addr = self.server_socket.accept()
                logger.info(f"Client connected from {addr}")
                self.client_socket = client
                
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
        if self.client_socket:
            self.client_socket.close()
            self.client_socket = None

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
                logger.info("Client disconnected")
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
                    break # Connection closed
                
                length = struct.unpack('!I', header)[0]
                if length > 1024:
                    # Sanity check for input events
                    continue
                    
                data = self.client_socket.recv(length)
                if not data:
                    break
                
                # Here we would parse JSON and use uinput
                # event = json.loads(data.decode('utf-8'))
                # self.input_injector.inject(event)
                
            except (ConnectionResetError, OSError):
                break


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
