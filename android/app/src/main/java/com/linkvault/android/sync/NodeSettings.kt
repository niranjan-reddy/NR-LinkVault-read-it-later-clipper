package com.linkvault.android.sync

import android.content.Context
import kotlinx.serialization.Serializable
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.json.Json

data class PairedNode(val baseUrl: String, val apiKey: String)

class NodeSettings(context: Context) {
    private val preferences = context.getSharedPreferences(PREFERENCES_NAME, Context.MODE_PRIVATE)

    fun pairedNode(): PairedNode? {
        val url = preferences.getString(KEY_BASE_URL, null) ?: return null
        val key = preferences.getString(KEY_API_KEY, null) ?: return null
        return PairedNode(url, key)
    }

    fun save(baseUrl: String, apiKey: String) {
        preferences.edit()
            .putString(KEY_BASE_URL, baseUrl.trim().trimEnd('/') + "/")
            .putString(KEY_API_KEY, apiKey.trim())
            .apply()
    }

    fun clear() {
        preferences.edit().remove(KEY_BASE_URL).remove(KEY_API_KEY).remove(KEY_LAST_SYNC).apply()
    }

    fun lastSync(): String? = preferences.getString(KEY_LAST_SYNC, null)

    fun saveLastSync(value: String) {
        preferences.edit().putString(KEY_LAST_SYNC, value).apply()
    }

    companion object {
        private const val PREFERENCES_NAME = "linkvault_node"
        private const val KEY_BASE_URL = "base_url"
        private const val KEY_API_KEY = "api_key"
        private const val KEY_LAST_SYNC = "last_sync"
    }
}

@Serializable
data class PairingPayload(
    val url: String,
    @kotlinx.serialization.SerialName("api_key") val apiKey: String,
) {
    fun validated(): PairingPayload {
        val normalized = url.trim().trimEnd('/')
        val parsed = java.net.URI(normalized)
        require(parsed.scheme == "http" || parsed.scheme == "https") { "Pairing URL must use HTTP or HTTPS" }
        require(!parsed.host.isNullOrBlank() && parsed.userInfo == null) { "Pairing URL must include a valid host" }
        require(parsed.path.trimEnd('/').endsWith("/api/v1")) { "Pairing URL must end in /api/v1" }
        require(apiKey.isNotBlank()) { "The QR code does not contain an API key" }
        return copy(url = "$normalized/", apiKey = apiKey.trim())
    }

    companion object {
        fun parse(json: String): PairingPayload = Json.decodeFromString<PairingPayload>(json).validated()
    }
}