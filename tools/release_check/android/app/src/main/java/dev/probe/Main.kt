package dev.probe
import android.app.Activity
import android.graphics.*
import android.os.*
import android.util.Log
import com.airbnb.lottie.*
import org.json.*
import java.io.*
import java.util.zip.ZipInputStream
// <files>/in/* and frames.json {"file": [frame, ...]} -> <files>/out/<file>.<frame>.png and report.json
class Main : Activity() {
    override fun onCreate(b: Bundle?) { super.onCreate(b); Thread { run() }.start() }
    private fun run() {
        val dir = File(getExternalFilesDir(null), "in").apply { mkdirs() }  // (made by adb, the app may not read it)
        while (!File(dir, "ready").exists()) Thread.sleep(200)
        val out = File(getExternalFilesDir(null), "out").apply { mkdirs() }
        val frames = JSONObject(File(dir, "frames.json").readText()); val report = JSONObject()
        for (name in frames.keys()) {
            val row = JSONObject(); report.put(name, row)
            try {
                val t0 = System.nanoTime()
                val r = if (name.endsWith(".lottie")) LottieCompositionFactory.fromZipStreamSync(this, ZipInputStream(File(dir, name).inputStream()), null)
                        else LottieCompositionFactory.fromJsonInputStreamSync(File(dir, name).inputStream(), null)
                val c = r.value ?: throw (r.exception ?: Exception("not read"))
                row.put("load_ms", (System.nanoTime() - t0) / 1e6); row.put("warnings", JSONArray(c.warnings))
                val d = LottieDrawable(); d.setComposition(c); d.setBounds(0, 0, 300, 420); d.setUseCompositionFrameRate(false)
                val at = frames.getJSONArray(name); val bmp = Bitmap.createBitmap(300, 420, Bitmap.Config.ARGB_8888); val cv = Canvas(bmp)
                val k = 300f / c.bounds.width()
                val m = Matrix().apply { setScale(k, k) }
                for (i in 0 until at.length()) {
                    bmp.eraseColor(Color.WHITE); d.setFrame(at.getInt(i)); d.draw(cv, m)
                    FileOutputStream(File(out, "$name.${at.getInt(i)}.png")).use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
                }
                val n = c.durationFrames.toInt(); var worst = 0.0; val t1 = System.nanoTime()
                for (f in 0 until n) { val t = System.nanoTime(); d.setFrame(f); d.draw(cv, m); worst = maxOf(worst, (System.nanoTime() - t) / 1e6) }
                row.put("draw_ms", (System.nanoTime() - t1) / 1e6 / n); row.put("worst_ms", worst)
            } catch (e: Throwable) { row.put("error", e.toString()) }
        }
        File(getExternalFilesDir(null), "report.json").writeText(report.toString(1)); Log.i("PROBE", "DONE")
    }
}
