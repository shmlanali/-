package com.shamlan.booster

import android.app.Activity
import android.content.Context
import android.net.Uri
import android.net.VpnService
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.wireguard.android.backend.GoBackend
import com.wireguard.android.backend.Tunnel
import com.wireguard.config.Config
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream

private val Background = Color(0xFF080D18)
private val Panel = Color(0xFF121C2D)
private val Accent = Color(0xFF55E6C1)
private val Muted = Color(0xFF9BAAC0)
private val Warning = Color(0xFFFFC56E)

private data class GameProfile(val title: String, val packageNames: List<String>)

private val gameProfiles = listOf(
    GameProfile("PUBG MOBILE", listOf("com.tencent.ig", "com.pubg.krmobile", "com.vng.pubgmobile")),
    GameProfile("BGMI", listOf("com.pubg.imobile")),
    GameProfile("CALL OF DUTY MOBILE", listOf("com.activision.callofduty.shooter", "com.garena.game.codm")),
    GameProfile("FREE FIRE", listOf("com.dts.freefireth", "com.dts.freefiremax")),
    GameProfile("MOBILE LEGENDS", listOf("com.mobile.legends"))
)

private class BoosterTunnel(private val stateChanged: (Tunnel.State) -> Unit) : Tunnel {
    override fun getName(): String = "shamlan"
    override fun onStateChange(newState: Tunnel.State) = stateChanged(newState)
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { BoosterHome() }
    }
}

@Composable
private fun BoosterHome() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var profileText by remember { mutableStateOf(ConfigVault.load(context)) }
    var selectedGame by remember { mutableStateOf(gameProfiles.first()) }
    var tunnelState by remember { mutableStateOf(Tunnel.State.DOWN) }
    var busy by remember { mutableStateOf(false) }
    var showDisclosure by remember { mutableStateOf(false) }
    var message by remember {
        mutableStateOf(
            if (profileText == null) "Import a WireGuard profile to configure your relay."
            else "Encrypted WireGuard profile is ready."
        )
    }
    var rxBytes by remember { mutableStateOf(0L) }
    var txBytes by remember { mutableStateOf(0L) }

    val backend = remember { GoBackend(context.applicationContext) }
    val tunnel = remember {
        BoosterTunnel { state ->
            (context as? ComponentActivity)?.runOnUiThread { tunnelState = state }
        }
    }

    val connectNow: () -> Unit = {
        val raw = profileText
        val installed = installedPackages(context, selectedGame)
        if (raw == null) {
            message = "Import a WireGuard .conf profile first."
        } else if (installed.isEmpty()) {
            message = "Install ${selectedGame.title} before enabling game-only routing."
        } else {
            busy = true
            message = "Validating profile and starting secure tunnel…"
            scope.launch {
                try {
                    val result = withContext(Dispatchers.IO) {
                        val routedText = routeOnlySelectedApps(raw, installed)
                        val parsed = parseAndValidateProfile(routedText)
                        backend.setState(tunnel, Tunnel.State.UP, parsed)
                    }
                    tunnelState = result
                    message = if (result == Tunnel.State.UP) {
                        "Tunnel interface is active. Launch the selected game to verify real traffic."
                    } else {
                        "The tunnel did not enter the active state."
                    }
                } catch (error: Exception) {
                    tunnelState = Tunnel.State.DOWN
                    message = "Could not connect: ${error.message ?: error.javaClass.simpleName}"
                } finally {
                    busy = false
                }
            }
        }
    }

    val vpnPermission = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) connectNow()
        else message = "VPN permission was not granted. No traffic was routed."
    }

    val profilePicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) {
            runCatching {
                val imported = readProfile(context, uri)
                parseAndValidateProfile(imported)
                ConfigVault.save(context, imported)
                imported
            }.onSuccess { imported ->
                profileText = imported
                message = "Profile validated and stored encrypted on this device."
            }.onFailure { error ->
                message = "Profile rejected: ${error.message ?: "invalid WireGuard configuration"}"
            }
        }
    }

    val connected = tunnelState == Tunnel.State.UP

    LaunchedEffect(connected) {
        if (connected) {
            while (isActive) {
                val traffic = withContext(Dispatchers.IO) {
                    runCatching {
                        val stats = backend.getStatistics(tunnel)
                        stats.totalRx() to stats.totalTx()
                    }.getOrDefault(0L to 0L)
                }
                rxBytes = traffic.first
                txBytes = traffic.second
                delay(1200)
            }
        } else {
            rxBytes = 0L
            txBytes = 0L
        }
    }

    if (showDisclosure) {
        AlertDialog(
            onDismissRequest = { showDisclosure = false },
            title = { Text("VPN traffic disclosure") },
            text = {
                Text(
                    "Only the installed game selected below will be routed through the WireGuard server in your imported profile. " +
                        "The relay operator can observe your public IP address and connection metadata. " +
                        "Use only a server you trust. VPN routing does not guarantee lower ping."
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    showDisclosure = false
                    val request = VpnService.prepare(context)
                    if (request != null) vpnPermission.launch(request) else connectNow()
                }) { Text("Continue") }
            },
            dismissButton = {
                TextButton(onClick = { showDisclosure = false }) { Text("Cancel") }
            }
        )
    }

    MaterialTheme {
        Surface(modifier = Modifier.fillMaxSize(), color = Background) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
                    .padding(20.dp),
                horizontalAlignment = Alignment.Start
            ) {
                Text("SHAMLAN", color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.Bold)
                Text("BOOSTER", color = Accent, fontSize = 32.sp, fontWeight = FontWeight.Black)
                Text("GAME-ONLY WIREGUARD ROUTING", color = Muted, fontSize = 11.sp)

                Spacer(Modifier.height(20.dp))
                Surface(color = Panel, shape = RoundedCornerShape(22.dp), modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(18.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                        Text("TUNNEL STATUS", color = Muted, fontSize = 11.sp)
                        Spacer(Modifier.height(8.dp))
                        Text(
                            if (connected) "VPN TUNNEL ACTIVE" else "NOT CONNECTED",
                            color = if (connected) Accent else Color.White,
                            fontSize = 21.sp,
                            fontWeight = FontWeight.Bold
                        )
                        Spacer(Modifier.height(8.dp))
                        Text(message, color = Muted, fontSize = 12.sp)
                        Spacer(Modifier.height(14.dp))
                        if (connected) {
                            Button(
                                onClick = {
                                    busy = true
                                    scope.launch {
                                        try {
                                            withContext(Dispatchers.IO) {
                                                backend.setState(tunnel, Tunnel.State.DOWN, null)
                                            }
                                            tunnelState = Tunnel.State.DOWN
                                            message = "Tunnel disconnected. Game traffic returned to the normal network."
                                        } catch (error: Exception) {
                                            message = "Disconnect error: ${error.message ?: "unknown"}"
                                        } finally {
                                            busy = false
                                        }
                                    }
                                },
                                enabled = !busy,
                                modifier = Modifier.fillMaxWidth()
                            ) { Text(if (busy) "PLEASE WAIT…" else "DISCONNECT") }
                        } else {
                            Button(
                                onClick = { showDisclosure = true },
                                enabled = !busy && profileText != null &&
                                    installedPackages(context, selectedGame).isNotEmpty(),
                                modifier = Modifier.fillMaxWidth()
                            ) { Text(if (busy) "CONNECTING…" else "CONNECT GAME") }
                        }
                    }
                }

                Spacer(Modifier.height(18.dp))
                Text("1. SELECT YOUR GAME", color = Color.White, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(8.dp))
                gameProfiles.forEach { game ->
                    val installed = installedPackages(context, game)
                    Button(
                        onClick = { selectedGame = game },
                        enabled = !connected && !busy,
                        modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Column(Modifier.fillMaxWidth()) {
                            Text(game.title, fontWeight = FontWeight.Bold)
                            Text(
                                if (installed.isEmpty()) "Not detected on this device"
                                else "Installed package detected",
                                fontSize = 10.sp
                            )
                        }
                    }
                }

                Spacer(Modifier.height(16.dp))
                Text("2. WIREGUARD SERVER PROFILE", color = Color.White, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(8.dp))
                Text(
                    if (profileText == null) "No server profile imported."
                    else "A profile is saved encrypted in app-private storage.",
                    color = Muted,
                    fontSize = 12.sp
                )
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                    Button(
                        onClick = { profilePicker.launch(arrayOf("*/*")) },
                        enabled = !connected && !busy,
                        modifier = Modifier.weight(1f)
                    ) { Text("IMPORT .CONF") }
                    Button(
                        onClick = {
                            ConfigVault.clear(context)
                            profileText = null
                            message = "Saved profile removed from this device."
                        },
                        enabled = profileText != null && !connected && !busy,
                        modifier = Modifier.weight(1f)
                    ) { Text("REMOVE") }
                }

                Spacer(Modifier.height(18.dp))
                Text("LIVE TUNNEL TRAFFIC", color = Color.White, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                    MetricCard("RECEIVED", formatBytes(rxBytes), Modifier.weight(1f))
                    MetricCard("SENT", formatBytes(txBytes), Modifier.weight(1f))
                }
                Spacer(Modifier.height(8.dp))
                Text(
                    "Ping, jitter, packet loss and in-game latency are not measured yet. They are deliberately not fabricated. " +
                        "A tunnel marked active does not by itself prove that the relay has completed a handshake.",
                    color = Warning,
                    fontSize = 11.sp
                )

                Spacer(Modifier.height(20.dp))
                Text(
                    "Single relay path • no multipath • no automatic server switching",
                    color = Muted,
                    fontSize = 10.sp
                )
                Text("SHAMLAN BOOSTER • 0.2.0", color = Muted, fontSize = 10.sp)
            }
        }
    }
}

@Composable
private fun MetricCard(label: String, value: String, modifier: Modifier = Modifier) {
    Surface(color = Panel, shape = RoundedCornerShape(15.dp), modifier = modifier) {
        Column(Modifier.padding(12.dp)) {
            Text(label, color = Muted, fontSize = 10.sp)
            Spacer(Modifier.height(6.dp))
            Text(value, color = Color.White, fontSize = 17.sp, fontWeight = FontWeight.Bold)
        }
    }
}

private fun installedPackages(context: Context, game: GameProfile): List<String> =
    game.packageNames.filter { packageName ->
        runCatching { context.packageManager.getApplicationInfo(packageName, 0) }.isSuccess
    }

private fun readProfile(context: Context, uri: Uri): String {
    val input = context.contentResolver.openInputStream(uri)
        ?: throw IllegalArgumentException("Could not open selected file")
    val output = ByteArrayOutputStream()
    input.use { stream ->
        val buffer = ByteArray(4096)
        var total = 0
        while (true) {
            val count = stream.read(buffer)
            if (count < 0) break
            total += count
            require(total <= 64 * 1024) { "Profile exceeds 64 KiB" }
            output.write(buffer, 0, count)
        }
    }
    return output.toByteArray().toString(Charsets.UTF_8)
}

private fun parseAndValidateProfile(text: String): Config {
    require(text.isNotBlank()) { "Profile is empty" }
    require(text.toByteArray(Charsets.UTF_8).size <= 64 * 1024) { "Profile exceeds 64 KiB" }
    val config = Config.parse(ByteArrayInputStream(text.toByteArray(Charsets.UTF_8)))
    require(config.peers.isNotEmpty()) { "No WireGuard [Peer] section found" }
    require(config.peers.any { it.endpoint.isPresent }) { "Peer Endpoint is missing" }
    val hasDefaultRoute = Regex(
        "(?im)^\\s*AllowedIPs\\s*=.*(?:0\\.0\\.0\\.0/0|::/0)"
    ).containsMatchIn(text)
    require(hasDefaultRoute) {
        "Profile must contain a full-tunnel AllowedIPs route (0.0.0.0/0 or ::/0)"
    }
    return config
}

private fun routeOnlySelectedApps(text: String, packageNames: List<String>): String {
    require(packageNames.isNotEmpty()) { "No installed game package was selected" }
    val lines = text.lines().toMutableList()
    val interfaceIndex = lines.indexOfFirst { it.trim().equals("[Interface]", ignoreCase = true) }
    require(interfaceIndex >= 0) { "Missing [Interface] section" }
    val peerIndex = (interfaceIndex + 1 until lines.size)
        .firstOrNull { lines[it].trim().equals("[Peer]", ignoreCase = true) }
        ?: throw IllegalArgumentException("Missing [Peer] section")

    for (index in (interfaceIndex + 1 until peerIndex).reversed()) {
        if (Regex("(?i)^\\s*(IncludedApplications|ExcludedApplications)\\s*=").containsMatchIn(lines[index])) {
            lines.removeAt(index)
        }
    }
    val updatedPeerIndex = lines.indexOfFirst { it.trim().equals("[Peer]", ignoreCase = true) }
    lines.add(updatedPeerIndex, "IncludedApplications = ${packageNames.joinToString(", ")}")
    return lines.joinToString("\n")
}

private fun formatBytes(value: Long): String = when {
    value < 1024L -> "$value B"
    value < 1024L * 1024L -> String.format("%.1f KB", value / 1024.0)
    value < 1024L * 1024L * 1024L -> String.format("%.1f MB", value / (1024.0 * 1024.0))
    else -> String.format("%.2f GB", value / (1024.0 * 1024.0 * 1024.0))
}
