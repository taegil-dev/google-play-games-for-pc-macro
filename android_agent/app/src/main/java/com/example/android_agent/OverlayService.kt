package com.example.android_agent

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.PixelFormat
import android.os.Build
import android.os.IBinder
import android.view.Gravity
import android.view.LayoutInflater
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.EditText
import android.widget.ImageButton
import android.widget.TextView
import android.widget.Toast
import androidx.core.app.NotificationCompat

class OverlayService : Service() {

    private lateinit var windowManager: WindowManager
    private var overlayView: View? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        windowManager = getSystemService(Context.WINDOW_SERVICE) as WindowManager
        startForegroundServiceNotification()
        showOverlayWindow()
    }

    private fun startForegroundServiceNotification() {
        val channelId = "overlay_service_channel"
        val channelName = "매크로 오버레이 서비스"
        val notificationManager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                channelId,
                channelName,
                NotificationManager.IMPORTANCE_LOW
            )
            notificationManager.createNotificationChannel(channel)
        }

        val notification: Notification = NotificationCompat.Builder(this, channelId)
            .setContentTitle("매크로 오버레이 실행 중")
            .setContentText("다른 앱 위에서 클릭, 스와이프 및 OCR 동작이 가능합니다.")
            .setSmallIcon(R.mipmap.ic_launcher)
            .build()

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(
                NOTIFICATION_ID,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
            )
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    private fun showOverlayWindow() {
        val inflater = getSystemService(Context.LAYOUT_INFLATER_SERVICE) as LayoutInflater
        val view = inflater.inflate(R.layout.overlay_control, null)
        overlayView = view

        val layoutParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = 100
            y = 200
        }

        // 윈도우 드래그 이벤트를 위한 헤더 터치 리스너
        val header = view.findViewById<View>(R.id.overlayHeader)
        header.setOnTouchListener(object : View.OnTouchListener {
            private var initialX = 0
            private var initialY = 0
            private var initialTouchX = 0f
            private var initialTouchY = 0f

            override fun onTouch(v: View?, event: MotionEvent): Boolean {
                when (event.action) {
                    MotionEvent.ACTION_DOWN -> {
                        initialX = layoutParams.x
                        initialY = layoutParams.y
                        initialTouchX = event.rawX
                        initialTouchY = event.rawY
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        layoutParams.x = initialX + (event.rawX - initialTouchX).toInt()
                        layoutParams.y = initialY + (event.rawY - initialTouchY).toInt()
                        windowManager.updateViewLayout(overlayView, layoutParams)
                        return true
                    }
                }
                return false
            }
        })

        val etX = view.findViewById<EditText>(R.id.etX)
        val etY = view.findViewById<EditText>(R.id.etY)
        val btnClick = view.findViewById<Button>(R.id.btnOverlayClick)
        val btnSwipe = view.findViewById<Button>(R.id.btnOverlaySwipe)
        val btnOcr = view.findViewById<Button>(R.id.btnOverlayOcr)
        val tvOcrResult = view.findViewById<TextView>(R.id.tvOcrResult)
        val btnClose = view.findViewById<ImageButton>(R.id.btnCloseOverlay)

        // 클릭 버튼
        btnClick.setOnClickListener {
            val service = MacroAccessibilityService.instance
            if (service == null) {
                Toast.makeText(this, "접근성 서비스를 먼저 활성화해주세요.", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }

            val x = etX.text.toString().toFloatOrNull() ?: 500f
            val y = etY.text.toString().toFloatOrNull() ?: 1000f

            service.dispatchClick(x, y) { success ->
                Toast.makeText(this, if (success) "클릭 성공 ($x, $y)" else "클릭 실패", Toast.LENGTH_SHORT).show()
            }
        }

        // 스와이프 버튼
        btnSwipe.setOnClickListener {
            val service = MacroAccessibilityService.instance
            if (service == null) {
                Toast.makeText(this, "접근성 서비스를 먼저 활성화해주세요.", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }

            val x = etX.text.toString().toFloatOrNull() ?: 500f
            val y = etY.text.toString().toFloatOrNull() ?: 1000f

            // 예시: (x, y)부터 (x, y - 500)으로 300ms 동안 드래그/스와이프
            service.dispatchSwipe(x, y, x, (y - 500f).coerceAtLeast(0f), 300) { success ->
                Toast.makeText(this, if (success) "스와이프 성공" else "스와이프 실패", Toast.LENGTH_SHORT).show()
            }
        }

        // OCR 스크린샷 인식 버튼
        btnOcr.setOnClickListener {
            val service = MacroAccessibilityService.instance
            if (service == null) {
                Toast.makeText(this, "접근성 서비스를 먼저 활성화해주세요.", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }

            tvOcrResult.text = "캡처 및 OCR 인식 진행 중..."

            // 필요에 따라 cropRect를 지정할 수 있음 (null이면 전체 화면)
            service.takeScreenshotAndOcr(cropRect = null) { detectedText, _ ->
                tvOcrResult.text = detectedText
            }
        }

        // 닫기 버튼
        btnClose.setOnClickListener {
            stopSelf()
        }

        windowManager.addView(overlayView, layoutParams)
        isRunning = true
    }

    override fun onDestroy() {
        super.onDestroy()
        if (overlayView != null) {
            windowManager.removeView(overlayView)
            overlayView = null
        }
        isRunning = false
    }

    companion object {
        private const val NOTIFICATION_ID = 1001
        var isRunning = false
            private set
    }
}
