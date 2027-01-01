package com.linkvault.android.ui

import android.app.Activity
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.QrCodeScanner
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import com.linkvault.android.sync.PairingPayload

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PairingScreen(viewModel: LibraryViewModel, onBack: () -> Unit) {
    val context = LocalContext.current
    val settings = remember { viewModel.nodeSettings() }
    val existing = remember { settings.pairedNode() }
    var isPaired by remember { mutableStateOf(existing != null) }
    var baseUrl by remember { mutableStateOf(existing?.baseUrl.orEmpty()) }
    var apiKey by remember { mutableStateOf(existing?.apiKey.orEmpty()) }
    var status by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var showSecurityNotice by remember { mutableStateOf(false) }
    fun acceptQr(json: String?) {
        if (json.isNullOrBlank()) return
        runCatching { PairingPayload.parse(json) }
            .onSuccess { payload ->
                baseUrl = payload.url
                apiKey = payload.apiKey
                error = null
                status = "QR code read. Save to pair this device."
            }
            .onFailure { error = it.message ?: "This is not a LinkVault pairing QR code." }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Desktop sync & pairing") },
                navigationIcon = {
                    androidx.compose.material3.IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
    ) { insets ->
        Column(
            modifier = Modifier.fillMaxSize().padding(insets).padding(18.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Text("Scan the pairing QR shown by the LinkVault desktop app, or enter its API URL and key.")
            Button(onClick = {
                val activity = context as? Activity
                if (activity == null) {
                    error = "Unable to start the QR scanner from this screen."
                } else {
                    GmsBarcodeScanning.getClient(activity).startScan()
                        .addOnSuccessListener { barcode: Barcode -> acceptQr(barcode.rawValue) }
                        .addOnFailureListener { failure -> error = failure.message ?: "QR scanning failed." }
                }
            }) {
                Icon(Icons.Default.QrCodeScanner, contentDescription = null)
                Text("Scan desktop QR", modifier = Modifier.padding(start = 8.dp))
            }
            OutlinedTextField(
                value = baseUrl,
                onValueChange = { baseUrl = it; error = null },
                modifier = Modifier.fillMaxWidth(),
                label = { Text("API base URL (ends in /api/v1)") },
                singleLine = true,
            )
            OutlinedTextField(
                value = apiKey,
                onValueChange = { apiKey = it; error = null },
                modifier = Modifier.fillMaxWidth(),
                label = { Text("X-API-Key") },
                singleLine = true,
            )
            Button(onClick = {
                runCatching { PairingPayload(baseUrl, apiKey).validated() }
                    .onSuccess { payload ->
                        settings.save(payload.url, payload.apiKey)
                        isPaired = true
                        viewModel.requestSync()
                        status = "Paired. Background sync is enabled and an initial sync was queued."
                        showSecurityNotice = true
                        error = null
                    }
                    .onFailure { error = it.message ?: "Enter a valid desktop URL and API key." }
            }, modifier = Modifier.fillMaxWidth()) { Text("Save pairing & sync") }
            Button(onClick = {
                settings.clear()
                isPaired = false
                baseUrl = ""
                apiKey = ""
                status = "Pairing removed. Local articles remain on this device."
            }, modifier = Modifier.fillMaxWidth(), enabled = isPaired) { Text("Unpair node") }
            status?.let { Text(it, color = MaterialTheme.colorScheme.primary) }
            error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            Text(
                "Sync uses the desktop /api/v1 protocol. Reading progress and deletions remain local because the desktop API does not expose them.",
                style = MaterialTheme.typography.bodySmall,
            )
            Text(
                "HTTP pairing is not encrypted. Use a trusted LAN or VPN/Tailscale; prefer HTTPS for access across untrusted networks.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.error,
            )
        }
    }

    if (showSecurityNotice) {
        AlertDialog(
            onDismissRequest = { showSecurityNotice = false },
            title = { Text("Protect your pairing key") },
            text = { Text("The API key is stored in this app's private preferences. The desktop's default HTTP transport does not encrypt it in transit; pair only over a trusted network or VPN, or use HTTPS.") },
            confirmButton = { TextButton(onClick = { showSecurityNotice = false }) { Text("Understood") } },
        )
    }
}