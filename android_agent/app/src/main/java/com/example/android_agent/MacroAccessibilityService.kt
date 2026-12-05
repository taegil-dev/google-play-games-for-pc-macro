package com.example.android_agent

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.annotation.SuppressLint
import android.graphics.Bitmap
import android.graphics.Path
import android.graphics.Rect
import android.view.Display
import android.view.accessibility.AccessibilityEvent
import android.widget.Toast
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions

@SuppressLint("AccessibilityPolicy")
class MacroAccessibilityService : AccessibilityService() {

    private val textRecognizer by lazy {
        TextRecognition.getClient(KoreanTextRecognizerOptions.Builder().build())
    }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        Toast.makeText(this, "접근성 서비스가 연결되었습니다.", Toast.LENGTH_SHORT).show()
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Accessibility events monitoring if needed
    }

    override fun onInterrupt() {
        instance = null
    }

    override fun onDestroy() {
        super.onDestroy()
        instance = null
    }

    /**
     * 특정 Coordinates (x, y)에 터치/클릭 제스처 실행
     */
    fun dispatchClick(x: Float, y: Float, callback: ((Boolean) -> Unit)? = null) {
        val path = Path().apply {
            moveTo(x, y)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, 50)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()

        dispatchGesture(gesture, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                callback?.invoke(true)
            }

            override fun onCancelled(gestureDescription: GestureDescription?) {
                callback?.invoke(false)
            }
        }, null)
    }

    /**
     * (startX, startY)부터 (endX, endY)까지 스와이프/드래그 제스처 실행
     */
    fun dispatchSwipe(
        startX: Float,
        startY: Float,
        endX: Float,
        endY: Float,
        durationMs: Long = 300,
        callback: ((Boolean) -> Unit)? = null
    ) {
        val path = Path().apply {
            moveTo(startX, startY)
            lineTo(endX, endY)
        }
        val stroke = GestureDescription.StrokeDescription(path, 0, durationMs)
        val gesture = GestureDescription.Builder().addStroke(stroke).build()

        dispatchGesture(gesture, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                callback?.invoke(true)
            }

            override fun onCancelled(gestureDescription: GestureDescription?) {
                callback?.invoke(false)
            }
        }, null)
    }

    /**
     * 화면 캡처(takeScreenshot) 실행 후, 특정 영역(cropRect) 또는 전체 화면 텍스트 OCR 인식
     */
    fun takeScreenshotAndOcr(cropRect: Rect? = null, onResult: (String, Bitmap?) -> Unit) {

        takeScreenshot(
            Display.DEFAULT_DISPLAY,
            mainExecutor,
            object : TakeScreenshotCallback {
                override fun onSuccess(screenshotResult: ScreenshotResult) {
                    val hardwareBuffer = screenshotResult.hardwareBuffer
                    val colorSpace = screenshotResult.colorSpace
                    val hwBitmap = Bitmap.wrapHardwareBuffer(hardwareBuffer, colorSpace)

                    if (hwBitmap == null) {
                        hardwareBuffer.close()
                        onResult("스크린샷 Bitmap 변환 실패", null)
                        return
                    }

                    // Hardware Buffer -> Software Bitmap (Read/Crop/MLKit 호환)
                    val swBitmap = hwBitmap.copy(Bitmap.Config.ARGB_8888, true)
                    hardwareBuffer.close()

                    val targetBitmap = if (cropRect != null && cropRect.width() > 0 && cropRect.height() > 0) {
                        try {
                            Bitmap.createBitmap(
                                swBitmap,
                                cropRect.left.coerceIn(0, swBitmap.width),
                                cropRect.top.coerceIn(0, swBitmap.height),
                                cropRect.width().coerceAtMost(swBitmap.width - cropRect.left),
                                cropRect.height().coerceAtMost(swBitmap.height - cropRect.top)
                            )
                        } catch (_: Exception) {
                            swBitmap
                        }
                    } else {
                        swBitmap
                    }

                    // ML Kit OCR 실행
                    val inputImage = InputImage.fromBitmap(targetBitmap, 0)
                    textRecognizer.process(inputImage)
                        .addOnSuccessListener { visionText ->
                            val detectedText = visionText.text.ifBlank { "(인식된 텍스트 없음)" }
                            onResult(detectedText, targetBitmap)
                        }
                        .addOnFailureListener { e ->
                            onResult("OCR 실패: ${e.localizedMessage}", targetBitmap)
                        }
                }

                override fun onFailure(errorCode: Int) {
                    onResult("캡처 실패 (errorCode=$errorCode)", null)
                }
            }
        )
    }

    companion object {
        var instance: MacroAccessibilityService? = null
            private set

        val isServiceEnabled: Boolean
            get() = instance != null
    }
}
