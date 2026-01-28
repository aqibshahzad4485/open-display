package com.opendisplay.client

import android.app.Activity
import android.content.Intent
import android.graphics.drawable.GradientDrawable
import android.media.MediaCodec
import android.media.MediaFormat
import android.os.Bundle
import android.util.Log
import android.view.MotionEvent
import android.view.Surface
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import android.widget.RadioButton
import android.widget.RadioGroup
import androidx.core.content.ContextCompat
import com.google.android.material.button.MaterialButton
import java.io.DataInputStream
import java.net.Socket
import java.nio.ByteBuffer
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.abs
import org.json.JSONObject
import android.os.Build
import android.util.DisplayMetrics
import android.content.SharedPreferences
import android.app.AlertDialog
import android.content.pm.ActivityInfo

class MainActivity : Activity(), SurfaceHolder.Callback {

    // UI Components
    private lateinit var mainScreen: ScrollView
    private lateinit var streamingView: FrameLayout
    private lateinit var surfaceView: SurfaceView
    private lateinit var statusText: TextView
    private lateinit var statusIndicator: View
    private lateinit var deviceInfo: TextView
    private lateinit var resolutionInfo: TextView
    private lateinit var connectButton: MaterialButton
    private lateinit var settingsButton: MaterialButton
    private lateinit var floatingCloseButton: FrameLayout

    // State
    private enum class ConnectionState {
        DISCONNECTED, CONNECTING, CONNECTED, STREAMING
    }

    private var currentState = ConnectionState.DISCONNECTED
    private var pendingMode = "mirror"
    private var decoder: MediaCodec? = null
    private var isRunning = AtomicBoolean(false)
    private var workerThread: Thread? = null
    private var socket: Socket? = null

    // Floating button drag
    private var dX = 0f
    private var dY = 0f
    private var lastAction = 0
    private var longPressStartTime = 0L
    private var isDraggable = false

    companion object {
        private const val HOST_IP = "127.0.0.1"
        private const val HOST_PORT = 6100
        private const val TAG = "OpenDisplayClient"
        private const val MIME_TYPE = "video/avc"
        private const val LONG_PRESS_DURATION = 500L
        
        private const val PREF_NAME = "OpenDisplayPrefs"
        private const val KEY_ORIENTATION = "orientation"
        private const val KEY_ALLOW_CONNECTION = "allow_connection"
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        // Keep screen on
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

        initViews()
        setupListeners()
        updateUI()
        
        // Apply saved settings
        applySettings()
        
        // Handle auto-connect intent
        handleIntent(intent)
    }
    
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleIntent(intent)
    }
    
    private fun handleIntent(intent: Intent) {
        val autoConnect = intent.getBooleanExtra("autoconnect", false)
        val mode = intent.getStringExtra("mode") ?: "mirror"
        
        // Check if connections are allowed
        val prefs = getSharedPreferences(PREF_NAME, MODE_PRIVATE)
        val allowConnection = prefs.getBoolean(KEY_ALLOW_CONNECTION, true)
        
        if (autoConnect && !allowConnection) {
            Log.w(TAG, "Connection attempt rejected due to settings")
            Toast.makeText(this, "PC Connection rejected by settings", Toast.LENGTH_SHORT).show()
            return
        }
        
        // Update UI to reflect mode
        if (mode == "extend") {
             findViewById<android.widget.RadioButton>(R.id.modeExtend).isChecked = true
        } else {
             findViewById<android.widget.RadioButton>(R.id.modeMirror).isChecked = true
        }
        
        if (autoConnect && currentState == ConnectionState.DISCONNECTED) {
            Log.i(TAG, "Auto-connecting in $mode mode")
            connect(mode)
        }
    }

    private fun initViews() {
        mainScreen = findViewById(R.id.mainScreen)
        streamingView = findViewById(R.id.streamingView)
        surfaceView = findViewById(R.id.surfaceView)
        statusText = findViewById(R.id.statusText)
        statusIndicator = findViewById(R.id.statusIndicator)
        deviceInfo = findViewById(R.id.deviceInfo)
        resolutionInfo = findViewById(R.id.resolutionInfo)
        connectButton = findViewById(R.id.connectButton)
        settingsButton = findViewById(R.id.settingsButton)
        floatingCloseButton = findViewById(R.id.floatingCloseButton)

        surfaceView.holder.addCallback(this)
    }

    private fun setupListeners() {
        connectButton.setOnClickListener {
            val mode = if (findViewById<android.widget.RadioButton>(R.id.modeExtend).isChecked) "extend" else "mirror"
            when (currentState) {
                ConnectionState.DISCONNECTED -> connect(mode)
                ConnectionState.CONNECTED, ConnectionState.STREAMING -> disconnect()
                else -> {}
            }
        }

        settingsButton.setOnClickListener {
            showSettingsDialog()
        }
        settingsButton.isEnabled = true
        
        setupFloatingButton()
    }

    private fun setupFloatingButton() {
        floatingCloseButton.setOnTouchListener { view, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    dX = view.x - event.rawX
                    dY = view.y - event.rawY
                    lastAction = MotionEvent.ACTION_DOWN
                    longPressStartTime = System.currentTimeMillis()
                    isDraggable = false
                }

                MotionEvent.ACTION_MOVE -> {
                    if (System.currentTimeMillis() - longPressStartTime > LONG_PRESS_DURATION) {
                        isDraggable = true
                    }
                    if (isDraggable) {
                        view.animate()
                            .x(event.rawX + dX)
                            .y(event.rawY + dY)
                            .setDuration(0)
                            .start()
                        lastAction = MotionEvent.ACTION_MOVE
                    }
                }

                MotionEvent.ACTION_UP -> {
                    if (lastAction == MotionEvent.ACTION_DOWN) {
                        // Tap - disconnect
                        disconnect()
                    }
                    isDraggable = false
                }
            }
            true
        }
    }

    private fun connect(mode: String = "mirror") {
        setState(ConnectionState.CONNECTING)
        pendingMode = mode
        
        // Show streaming view - this will trigger surfaceCreated
        // If surface is already created (e.g. view was already visible), surfaceCreated won't fire?
        // But we switch visibility from GONE to VISIBLE, so it should fire.
        runOnUiThread {
            mainScreen.visibility = View.GONE
            streamingView.visibility = View.VISIBLE
        }
    }

    private fun disconnect() {
        try {
            stopStreaming()
        } catch (e: Exception) {
            Log.e(TAG, "Error during disconnect", e)
        }
        // Ensure we return to main screen
        runOnUiThread {
            try {
                mainScreen.visibility = View.VISIBLE
                streamingView.visibility = View.GONE
            } catch (e: Exception) {
                Log.e(TAG, "Error updating UI", e)
            }
        }
        setState(ConnectionState.DISCONNECTED)
    }

    private fun setState(newState: ConnectionState) {
        currentState = newState
        runOnUiThread { updateUI() }
    }

    private fun updateUI() {
        when (currentState) {
            ConnectionState.DISCONNECTED -> {
                mainScreen.visibility = View.VISIBLE
                streamingView.visibility = View.GONE
                statusText.text = getString(R.string.status_disconnected)
                updateStatusIndicator(R.color.status_disconnected)
                connectButton.text = getString(R.string.btn_connect)
                connectButton.icon = ContextCompat.getDrawable(this, R.drawable.ic_cast)
                connectButton.isEnabled = true  // CRITICAL: Re-enable button
                deviceInfo.visibility = View.GONE
                resolutionInfo.visibility = View.GONE
            }

            ConnectionState.CONNECTING -> {
                statusText.text = getString(R.string.status_connecting)
                updateStatusIndicator(R.color.status_connecting)
                connectButton.isEnabled = false
                deviceInfo.visibility = View.VISIBLE
                deviceInfo.text = getString(R.string.device_info, "${Build.MANUFACTURER} ${Build.MODEL}")
            }

            ConnectionState.DISCONNECTED -> {
                statusText.text = getString(R.string.status_disconnected)
                updateStatusIndicator(R.color.status_disconnected)
                connectButton.text = getString(R.string.btn_connect)
                connectButton.icon = ContextCompat.getDrawable(this, R.drawable.ic_cast)
                connectButton.isEnabled = true
                deviceInfo.visibility = View.VISIBLE
                deviceInfo.text = getString(R.string.device_info, "${Build.MANUFACTURER} ${Build.MODEL}")
                resolutionInfo.visibility = View.GONE
            }

            ConnectionState.CONNECTED -> {
                statusText.text = getString(R.string.status_connected)
                updateStatusIndicator(R.color.status_connected)
                connectButton.text = getString(R.string.btn_disconnect)
                connectButton.icon = null
                connectButton.isEnabled = true
                deviceInfo.visibility = View.VISIBLE
                deviceInfo.text = getString(R.string.device_info, "Linux Host")
            }

            ConnectionState.STREAMING -> {
                mainScreen.visibility = View.GONE
                streamingView.visibility = View.VISIBLE
                hideSystemUI()
            }
        }
    }

    private fun updateStatusIndicator(colorRes: Int) {
        val drawable = statusIndicator.background as? GradientDrawable
        drawable?.setColor(ContextCompat.getColor(this, colorRes))
    }

    private fun hideSystemUI() {
        window.decorView.systemUiVisibility = (View.SYSTEM_UI_FLAG_FULLSCREEN
                or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY)
    }

    override fun surfaceCreated(holder: SurfaceHolder) {
        if (currentState == ConnectionState.CONNECTING) {
            // Now surface is ready, start the stream with the pending mode
            startStreaming(holder.surface)
        }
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
                connectAndStream(surface, pendingMode)
            } catch (e: Exception) {
                Log.e(TAG, "Stream error", e)
                // Show error to user
                runOnUiThread {
                    Toast.makeText(this@MainActivity, "Connection lost: ${e.message}", Toast.LENGTH_SHORT).show()
                }
                // Return to main screen on error
                disconnect()
            } finally {
                // Always clean up when thread exits
                if (currentState != ConnectionState.DISCONNECTED) {
                    disconnect()
                }
            }
        }.apply { start() }
    }

    private fun stopStreaming() {
        isRunning.set(false)
        
        // Interrupt and wait for worker thread
        try {
            if (workerThread != null && workerThread != Thread.currentThread()) {
                workerThread?.interrupt()
                workerThread?.join(1000)
            }
        } catch (e: Exception) {
            Log.e(TAG, "Error stopping worker thread", e)
        }
        
        // Clean up decoder
        try {
            decoder?.stop()
        } catch (e: Exception) {
            Log.e(TAG, "Error stopping decoder", e)
        }
        
        try {
            decoder?.release()
        } catch (e: Exception) {
            Log.e(TAG, "Error releasing decoder", e)
        }
        
        // Force close socket to unblock readInt
        try {
            socket?.close()
        } catch (e: Exception) {
            Log.e(TAG, "Error closing socket", e)
        }
        
        socket = null
        decoder = null
        workerThread = null
    }

    private fun connectAndStream(surface: Surface, mode: String) {
        try {
            // Set connection timeout to avoid hanging
            socket = Socket()
            socket!!.connect(java.net.InetSocketAddress(HOST_IP, HOST_PORT), 5000)
            
            // Send device info to server
            val displayMetrics = resources.displayMetrics
            val deviceInfo = JSONObject().apply {
                put("width", displayMetrics.widthPixels)
                put("height", displayMetrics.heightPixels)
                put("density", displayMetrics.densityDpi)
                put("model", Build.MODEL)
                put("manufacturer", Build.MANUFACTURER)
                put("mode", mode)
            }
            
            val infoBytes = deviceInfo.toString().toByteArray(Charsets.UTF_8)
            val lengthBytes = ByteBuffer.allocate(4).putInt(infoBytes.size).array()
            socket!!.getOutputStream().write(lengthBytes)
            socket!!.getOutputStream().write(infoBytes)
            socket!!.getOutputStream().flush()
            
            Log.i(TAG, "Sent device info: ${deviceInfo}")
            setState(ConnectionState.CONNECTED)

            // Configure Decoder
            val format = MediaFormat.createVideoFormat(MIME_TYPE, 1920, 1080)
            format.setInteger(MediaFormat.KEY_LOW_LATENCY, 1)

            decoder = MediaCodec.createDecoderByType(MIME_TYPE)
            decoder!!.configure(format, surface, null, 0)
            decoder!!.start()

            setState(ConnectionState.STREAMING)

            setState(ConnectionState.STREAMING)

            val inputStream = DataInputStream(socket!!.getInputStream())
            val bufferInfo = MediaCodec.BufferInfo()

            while (isRunning.get()) {
                val length = try {
                    inputStream.readInt()
                } catch (e: Exception) {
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
            // If explicit close caused this, it's expected
            if (isRunning.get()) {
                 throw e
            }
        } finally {
            try {
                socket?.close()
            } catch (e: Exception) {}
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        stopStreaming()
    }

    private fun applySettings() {
        val prefs = getSharedPreferences(PREF_NAME, MODE_PRIVATE)
        val orientation = prefs.getString(KEY_ORIENTATION, "landscape")
        
        requestedOrientation = when (orientation) {
            "portrait" -> ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
            "auto" -> ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
            else -> ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE
        }
    }

    private fun showSettingsDialog() {
        val prefs = getSharedPreferences(PREF_NAME, MODE_PRIVATE)
        val currentOrientation = prefs.getString(KEY_ORIENTATION, "landscape")
        val allowConnection = prefs.getBoolean(KEY_ALLOW_CONNECTION, true)
        
        // Using programmatic build for simplicity for now as adding a layout file requires more steps
        
        val options = arrayOf(
            getString(R.string.pref_orientation_landscape),
            getString(R.string.pref_orientation_portrait),
            getString(R.string.pref_orientation_auto)
        )
        
        val values = arrayOf("landscape", "portrait", "auto")
        var selectedIndex = values.indexOf(currentOrientation).takeIf { it >= 0 } ?: 0
        
        // Simple SingleChoice dialog for orientation for now, adding toggle later or using custom view
        // Let's use a custom view approach in code since we don't have R.layout.dialog_settings yet
        
        val builder = AlertDialog.Builder(this)
        builder.setTitle(getString(R.string.settings_title))
        
        // Create container
        val container = android.widget.LinearLayout(this).apply {
            orientation = android.widget.LinearLayout.VERTICAL
            setPadding(50, 40, 50, 40)
        }
        
        // Allow Connection Switch
        val switchConnect = android.widget.Switch(this).apply {
            text = getString(R.string.pref_allow_connection)
            isChecked = allowConnection
            textSize = 16f
            setPadding(0, 0, 0, 40)
        }
        container.addView(switchConnect)
        
        // Orientation Label
        val lblOrientation = android.widget.TextView(this).apply {
            text = getString(R.string.pref_orientation)
            textSize = 14f
            alpha = 0.7f
        }
        container.addView(lblOrientation)
        
        // Orientation Spinner/RadioGroup
        val radioGroup = RadioGroup(this).apply {
            orientation = RadioGroup.VERTICAL
        }
        
        for (i in options.indices) {
            val rb = android.widget.RadioButton(this).apply {
                text = options[i]
                id = i
                if (i == selectedIndex) isChecked = true
            }
            radioGroup.addView(rb)
        }
        container.addView(radioGroup)
        
        builder.setView(container)
        
        builder.setPositiveButton(getString(R.string.pref_save)) { _, _ ->
            val newIndex = radioGroup.checkedRadioButtonId
            val newOrientation = if (newIndex >= 0) values[newIndex] else "landscape"
            val newAllow = switchConnect.isChecked
            
            prefs.edit().apply {
                putString(KEY_ORIENTATION, newOrientation)
                putBoolean(KEY_ALLOW_CONNECTION, newAllow)
                apply()
            }
            
            applySettings()
        }
        
        builder.setNegativeButton(getString(R.string.pref_cancel), null)
        builder.show()
    }
}
