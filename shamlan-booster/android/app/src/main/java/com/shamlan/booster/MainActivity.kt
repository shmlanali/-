package com.shamlan.booster

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val Background = Color(0xFF080D18)
private val Panel = Color(0xFF121C2D)
private val Accent = Color(0xFF55E6C1)
private val Muted = Color(0xFF9BAAC0)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { BoosterHome() }
    }
}

@Composable
private fun BoosterHome() {
    MaterialTheme {
        Surface(modifier = Modifier.fillMaxSize(), color = Background) {
            Column(
                modifier = Modifier.fillMaxSize().padding(22.dp),
                horizontalAlignment = Alignment.Start
            ) {
                Text("SHAMLAN", color = Color.White, fontSize = 15.sp, fontWeight = FontWeight.Bold)
                Text("BOOSTER", color = Accent, fontSize = 30.sp, fontWeight = FontWeight.Black)
                Text("GAME NETWORK OPTIMIZER", color = Muted, fontSize = 11.sp)
                Spacer(Modifier.height(28.dp))
                Surface(color = Panel, shape = RoundedCornerShape(24.dp), modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                        Text("NETWORK STATUS", color = Muted, fontSize = 11.sp)
                        Spacer(Modifier.height(10.dp))
                        Text("NOT CONNECTED", color = Color.White, fontSize = 21.sp, fontWeight = FontWeight.Bold)
                        Spacer(Modifier.height(8.dp))
                        Text("VPN engine is not integrated yet", color = Muted, fontSize = 12.sp)
                        Spacer(Modifier.height(18.dp))
                        Button(
                            onClick = {},
                            enabled = false,
                            colors = ButtonDefaults.buttonColors(containerColor = Accent)
                        ) { Text("BOOST", color = Background, fontWeight = FontWeight.Bold) }
                    }
                }
                Spacer(Modifier.height(18.dp))
                Text("LIVE NETWORK METRICS", color = Color.White, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(10.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxWidth()) {
                    MetricCard("PING", "--", Modifier.weight(1f))
                    MetricCard("JITTER", "--", Modifier.weight(1f))
                    MetricCard("LOSS", "--", Modifier.weight(1f))
                }
                Spacer(Modifier.height(22.dp))
                Text("GAME LIBRARY", color = Color.White, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(8.dp))
                Text("Game discovery and per-app routing will be added with the VPN service.", color = Muted, fontSize = 13.sp)
                Spacer(Modifier.weight(1f))
                Text("EARLY DEVELOPMENT BUILD • 0.1.0", color = Muted, fontSize = 10.sp)
            }
        }
    }
}

@Composable
private fun MetricCard(label: String, value: String, modifier: Modifier = Modifier) {
    Surface(color = Panel, shape = RoundedCornerShape(16.dp), modifier = modifier) {
        Column(Modifier.padding(12.dp)) {
            Text(label, color = Muted, fontSize = 10.sp)
            Spacer(Modifier.height(6.dp))
            Text(value, color = Color.White, fontSize = 20.sp, fontWeight = FontWeight.Bold)
        }
    }
}
