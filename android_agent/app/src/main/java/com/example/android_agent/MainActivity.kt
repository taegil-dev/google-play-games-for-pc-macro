package com.example.android_agent

import android.annotation.SuppressLint
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.net.toUri

class MainActivity : AppCompatActivity() {

    private lateinit var btnOverlayPermission: Button
    private lateinit var btnAccessibilityPermission: Button
    private lateinit var btnToggleOverlay: Button
    private lateinit var tvStatus: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        btnOverlayPermission = findViewById(R.id.btnOverlayPermission)
        btnAccessibilityPermission = findViewById(R.id.btnAccessibilityPermission)
        btnToggleOverlay = findViewById(R.id.btnToggleOverlay)
        tvStatus = findViewById(R.id.tvStatus)

        btnOverlayPermission.setOnClickListener {
            if (!Settings.canDrawOverlays(this)) {
                val intent = Intent(
                    Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                    "package:$packageName".toUri()
                )
                startActivity(intent)
            } else {
                Toast.makeText(this, "다른 앱 위에 그리기 권한이 이미 허용되어 있습니다.", Toast.LENGTH_SHORT).show()
            }
        }

        btnAccessibilityPermission.setOnClickListener {
            val intent = Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)
            startActivity(intent)
        }

        btnToggleOverlay.setOnClickListener {
            if (!Settings.canDrawOverlays(this)) {
                Toast.makeText(this, "다른 앱 위에 그리기 권한을 먼저 허용해주세요.", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }

            if (MacroAccessibilityService.instance == null) {
                Toast.makeText(this, "접근성 서비스를 먼저 활성화해주세요.", Toast.LENGTH_SHORT).show()
                return@setOnClickListener
            }

            if (OverlayService.isRunning) {
                stopService(Intent(this, OverlayService::class.java))
                btnToggleOverlay.text = "오버레이 컨트롤 실행"
            } else {
                val serviceIntent = Intent(this, OverlayService::class.java)
                startForegroundService(serviceIntent)
                btnToggleOverlay.text = "오버레이 컨트롤 종료"
            }
        }
    }

    override fun onResume() {
        super.onResume()
        updateStatusText()
    }

    @SuppressLint("SetTextI18n")
    private fun updateStatusText() {
        val overlayGranted = Settings.canDrawOverlays(this)
        val accessibilityEnabled = MacroAccessibilityService.instance != null

        val overlayStatus = if (overlayGranted) "허용됨" else "미허용"
        val accessibilityStatus = if (accessibilityEnabled) "활성화됨" else "비활성화됨"

        tvStatus.text = "오버레이 권한: $overlayStatus\n접근성 서비스: $accessibilityStatus"

        if (OverlayService.isRunning) {
            btnToggleOverlay.text = "오버레이 컨트롤 종료"
        } else {
            btnToggleOverlay.text = "오버레이 컨트롤 실행"
        }
    }
}
