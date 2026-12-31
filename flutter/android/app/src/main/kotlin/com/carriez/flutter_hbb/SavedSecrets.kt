package com.carriez.flutter_hbb

import android.app.Activity
import android.app.KeyguardManager
import android.content.Context
import android.hardware.biometrics.BiometricManager.Authenticators
import android.hardware.biometrics.BiometricPrompt
import android.os.Build
import android.os.CancellationSignal
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyPermanentlyInvalidatedException
import android.security.keystore.KeyProperties
import android.util.Log
import ffi.FFI
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import java.io.File
import java.security.KeyStore
import java.security.SecureRandom
import java.security.UnrecoverableKeyException
import javax.crypto.AEADBadTagException
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import kotlin.concurrent.thread

/**
 * Keeps the key of the passwords that this phone saves for other computers.
 *
 * The passwords are sealed in Rust (hbb_common, saved_secrets) with a random key. That key lies here only
 * wrapped by a key of Android Keystore, which cannot leave the phone and works only for a moment after the
 * fingerprint or the PIN of the phone. Without a screen lock there is no such key, and then nothing is saved.
 */
class SavedSecrets(private val activity: Activity) {
    companion object {
        private const val TAG = "SavedSecrets"
        private const val REQUEST = 4207
        private const val STORE = "AndroidKeyStore"
        private const val ALIAS = "saved_secrets"
        private const val FILE = "saved_secrets.key"
        private const val CIPHER = "AES/GCM/NoPadding"
        private const val IV_BYTES = 12
        private const val ASKED_FOR_SECONDS = 30
        private const val AWAY_MS = 5 * 60 * 1000L
    }

    private val keyguard by lazy {
        activity.getSystemService(Context.KEYGUARD_SERVICE) as KeyguardManager
    }
    private val handler = Handler(Looper.getMainLooper())
    private val close = Runnable { forget() }
    private var waiting: MethodChannel.Result? = null
    private var open = false
    private var away = false
    private var held: Runnable? = null
    private var leftAt = 0L

    fun handle(call: MethodCall, result: MethodChannel.Result): Boolean {
        if (call.method != "open_saved_secrets") return false
        val id = call.argument<String>("id") ?: ""
        val save = call.argument<Boolean>("save") ?: false
        when {
            waiting != null -> answer(result, "cancelled")
            !save && !FFI.hasSavedSecrets(id) -> answer(result, "none")
            // The key went with the screen lock and there can be no other one, so all that was saved goes too.
            !keyguard.isDeviceSecure -> {
                forget()
                answer(result, "no_screen_lock", FFI.removeSavedSecrets())
            }
            open -> answer(result, "open")
            else -> {
                waiting = result
                val question = Runnable {
                    ask(call.argument<String>("title") ?: "", call.argument<String>("text") ?: "")
                }
                // A connection that comes back while nobody sees the app: it waits until somebody can answer.
                if (away) held = question else question.run()
            }
        }
        return true
    }

    private fun answer(result: MethodChannel.Result, state: String, lost: Int = 0) {
        Log.i(TAG, "$state, lost $lost")
        result.success(mapOf("state" to state, "lost" to maxOf(lost, 0)))
    }

    private fun done(state: String, lost: Int = 0) {
        val result = waiting ?: return
        waiting = null
        answer(result, state, lost)
    }

    private fun ask(title: String, text: String) {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                BiometricPrompt.Builder(activity)
                    .setTitle(title)
                    .setDescription(text)
                    .setAllowedAuthenticators(Authenticators.BIOMETRIC_STRONG or Authenticators.DEVICE_CREDENTIAL)
                    .build()
                    .authenticate(
                        CancellationSignal(),
                        activity.mainExecutor,
                        object : BiometricPrompt.AuthenticationCallback() {
                            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult?) =
                                confirmed()

                            override fun onAuthenticationError(errorCode: Int, errString: CharSequence?) {
                                Log.i(TAG, "not confirmed, $errorCode")
                                done("cancelled")
                            }
                        }
                    )
            } else {
                @Suppress("DEPRECATION")
                val intent = keyguard.createConfirmDeviceCredentialIntent(title, text)
                activity.startActivityForResult(intent, REQUEST)
            }
        } catch (e: Exception) {
            Log.e(TAG, "cannot ask: ${e.javaClass.simpleName}")
            done("failed")
        }
    }

    fun onResult(requestCode: Int, resultCode: Int): Boolean {
        if (requestCode != REQUEST) return false
        if (resultCode == Activity.RESULT_OK) confirmed() else done("cancelled")
        return true
    }

    private fun confirmed() {
        thread {
            // No key means that nothing can be kept. What is still kept in the former way is removed then.
            val key = try {
                read() ?: renew()
            } catch (e: Exception) {
                Log.e(TAG, "no key: ${e.javaClass.simpleName}")
                ByteArray(0)
            }
            val lost = FFI.setSavedSecretsKey(key)
            val ok = key.isNotEmpty() && lost >= 0
            key.fill(0)
            activity.runOnUiThread {
                open = ok
                // The screen was closed meanwhile: nobody is there to use it.
                if (waiting == null) forget() else done(if (ok) "open" else "failed", lost)
            }
        }
    }

    private fun file() = File(activity.noBackupFilesDir, FILE)

    /** Null if there is none yet, or if it can never be opened again: the screen lock was removed since. */
    private fun read(): ByteArray? {
        val file = file()
        if (!file.exists()) return null
        val saved = file.readBytes()
        if (saved.size <= IV_BYTES) return null
        return try {
            val keyStore = KeyStore.getInstance(STORE).apply { load(null) }
            val wrapping = keyStore.getKey(ALIAS, null) as? SecretKey ?: return null
            Cipher.getInstance(CIPHER).run {
                init(Cipher.DECRYPT_MODE, wrapping, GCMParameterSpec(128, saved, 0, IV_BYTES))
                doFinal(saved, IV_BYTES, saved.size - IV_BYTES)
            }
        } catch (e: KeyPermanentlyInvalidatedException) {
            null
        } catch (e: UnrecoverableKeyException) {
            null
        } catch (e: AEADBadTagException) {
            null
        }
    }

    private fun renew(): ByteArray {
        Log.i(TAG, "a new key")
        val spec = KeyGenParameterSpec.Builder(
            ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
        )
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .setUserAuthenticationRequired(true)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            spec.setUserAuthenticationParameters(
                ASKED_FOR_SECONDS,
                KeyProperties.AUTH_BIOMETRIC_STRONG or KeyProperties.AUTH_DEVICE_CREDENTIAL
            )
        } else {
            @Suppress("DEPRECATION")
            spec.setUserAuthenticationValidityDurationSeconds(ASKED_FOR_SECONDS)
        }
        val wrapping = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, STORE).run {
            init(spec.build())
            generateKey()
        }
        val key = ByteArray(32).also { SecureRandom().nextBytes(it) }
        val cipher = Cipher.getInstance(CIPHER).apply { init(Cipher.ENCRYPT_MODE, wrapping) }
        check(cipher.iv.size == IV_BYTES)
        val part = File(activity.noBackupFilesDir, "$FILE.part")
        part.writeBytes(cipher.iv + cipher.doFinal(key))
        check(part.renameTo(file()))
        return key
    }

    private fun forget() {
        if (open) Log.i(TAG, "closed")
        open = false
        FFI.forgetSavedSecretsKey()
    }

    /** The app is not seen any more. After a while the key is gone, and the next connection asks again. */
    fun left() {
        away = true
        leftAt = SystemClock.elapsedRealtime()
        handler.postDelayed(close, AWAY_MS)
    }

    fun back() {
        handler.removeCallbacks(close)
        if (open && SystemClock.elapsedRealtime() - leftAt >= AWAY_MS) forget()
        away = false
        // Not before the app is really in front, or Android refuses to ask.
        held?.let { handler.post(it) }
        held = null
    }

    fun gone() {
        handler.removeCallbacks(close)
        held = null
        done("cancelled")
        forget()
    }
}
