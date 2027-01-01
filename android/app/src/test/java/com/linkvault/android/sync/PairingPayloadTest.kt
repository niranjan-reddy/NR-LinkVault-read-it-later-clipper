package com.linkvault.android.sync

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class PairingPayloadTest {
    @Test
    fun parsesDesktopQrPayloadAndNormalizesBaseUrl() {
        val payload = PairingPayload.parse("""{"url":"http://192.168.1.4:8768/api/v1","api_key":"secret"}""")
        assertEquals("http://192.168.1.4:8768/api/v1/", payload.url)
        assertEquals("secret", payload.apiKey)
    }

    @Test
    fun rejectsInvalidSchemesAndEmptyKeys() {
        assertThrows(IllegalArgumentException::class.java) {
            PairingPayload("file:///tmp/api/v1", "secret").validated()
        }
        assertThrows(IllegalArgumentException::class.java) {
            PairingPayload("https://node.example/api/v1", " ").validated()
        }
    }
}