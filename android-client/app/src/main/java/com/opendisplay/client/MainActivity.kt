package com.opendisplay.client

import android.app.Activity
import android.media.MediaCodec
import android.media.MediaFormat
import android.os.Bundle
import android.util.Log
import android.view.Surface
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.View
import android.view.WindowManager
import android.widget.TextView
import java.io.DataInputStream
import java.io.IOException
import java.net.Socket
import java.nio.ByteBuffer
import java.util.concurrent.atomic.AtomicBoolean

class MainActivity : Activity(), SurfaceHolder.Callback {

    private lateinit var surfaceView: SurfaceView
    private lateinit var statusText: TextView
    private var decoder: MediaCodec? = null
    private var isRunning = AtomicBoolean(false)
    private var workerThread: Thread? = null

    companion object {
        private const val HOST_IP = "127.0.0.1" // Because of 'adb reverse'
        private const val HOST_PORT = 6100
        private const val TAG = "OpenDisplayClient"
        private const val MIME_TYPE = "video/avc"
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        
        // Fullscreen, keep screen on
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        window.decorView.systemUiVisibility = (View.SYSTEM_UI_FLAG_FULLSCREEN
                or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY)

        setContentView(R.layout.activity_main)

        surfaceView = findViewById(R.id.surfaceView)
        statusText = findViewById(R.id.statusText)
        surfaceView.holder.addCallback(this)
    }

    override fun surfaceCreated(holder: SurfaceHolder) {
        startStreaming(holder.surface)
    }

    override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {}
    override fun surfaceDestroyed(holder: SurfaceHolder) {
        stopStreaming()
    }

    private fun startStreaming(surface: Surface) {
        if (isRunning.get()) return
        isRunning.set(true)
        
        workerThread = Thread {
            try {
                connectAndStream(surface)
            } catch (e: Exception) {
                Log.e(TAG, "Stream error", e)
                runOnUiThread { statusText.text = "Error: ${e.message}" }
            }
        }.apply { start() }
    }

    private fun stopStreaming() {
        isRunning.set(false)
        workerThread?.interrupt()
        try {
            decoder?.stop()
            decoder?.release()
        } catch (e: Exception) {
            e.printStackTrace()
        }
        decoder = null
    }

    private fun connectAndStream(surface: Surface) {
        runOnUiThread { statusText.text = "Connecting to $HOST_IP:$HOST_PORT..." }
        
        var socket: Socket? = null
        try {
            socket = Socket(HOST_IP, HOST_PORT)
            runOnUiThread { statusText.visibility = View.GONE }
            
            // Configure Decoder
            // We assume 1920x1080 for now, but SPS/PPS in stream usually auto-configures the codec
            val format = MediaFormat.createVideoFormat(MIME_TYPE, 1920, 1080)
            // Low latency tuning
            format.setInteger(MediaFormat.KEY_LOW_LATENCY, 1)
            
            decoder = MediaCodec.createDecoderByType(MIME_TYPE)
            decoder!!.configure(format, surface, null, 0)
            decoder!!.start()

            val inputStream = DataInputStream(socket.getInputStream())
            val bufferInfo = MediaCodec.BufferInfo()

            while (isRunning.get()) {
                // Read Length
                val length = try {
                    inputStream.readInt()
                } catch (e: Exception) {
                    // EOF or error
                    break
                }
                
                if (length > 1000000 || length < 0) {
                    Log.w(TAG, "Invalid frame size: $length")
                    continue
                }

                val data = ByteArray(length)
                inputStream.readFully(data)

                // Feed to Decoder
                val inputIndex = decoder!!.dequeueInputBuffer(10000)
                if (inputIndex >= 0) {
                    val inputBuffer = decoder!!.getInputBuffer(inputIndex)
                    inputBuffer?.clear()
                    inputBuffer?.put(data)
                    decoder!!.queueInputBuffer(inputIndex, 0, length, 0, 0)
                }

                // Release Output buffers to render
                var outputIndex = decoder!!.dequeueOutputBuffer(bufferInfo, 0)
                while (outputIndex >= 0) {
                    decoder!!.releaseOutputBuffer(outputIndex, true)
                    outputIndex = decoder!!.dequeueOutputBuffer(bufferInfo, 0)
                }
            }

        } catch (e: Exception) {
           throw e 
        } finally {
            socket?.close()
        }
    }
}
