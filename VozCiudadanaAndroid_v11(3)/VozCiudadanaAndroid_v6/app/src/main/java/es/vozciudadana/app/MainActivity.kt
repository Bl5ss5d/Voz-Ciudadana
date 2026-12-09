package es.vozciudadana.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import org.json.JSONObject

private enum class Vote(val label: String) {
    FAVOR("A favor"), CONTRA("En contra"), BLANCO("En blanco")
}
private data class Proposal(
    val id: String,
    val title: String,
    val summary: String,
    val category: String,
    val source: String,
    val startsAt: Long,
    val durationSeconds: Long = 10_800L,
    val isDemo: Boolean = true
) {
    val endsAt: Long get() = startsAt + durationSeconds
    fun remaining(now: Long) = (endsAt - now).coerceAtLeast(0L)
    fun isUpcoming(now: Long) = now < startsAt
    fun isOpen(now: Long) = now >= startsAt && now < endsAt
    fun isClosed(now: Long) = now >= endsAt
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { VozCiudadanaApp() }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun VozCiudadanaApp() {
    val context = androidx.compose.ui.platform.LocalContext.current
    val prefs = remember { context.getSharedPreferences("voz_ciudadana_demo", 0) }
    var now by remember { mutableLongStateOf(System.currentTimeMillis() / 1000L) }
    LaunchedEffect(Unit) {
        while (true) {
            now = System.currentTimeMillis() / 1000L
            delay(1000L)
        }
    }

    // Keep demo start times stable across app restarts. This is still only local demo data.
    val proposals = remember {
        fun persistedStart(key: String, initialOffsetSeconds: Long): Long {
            val stored = prefs.getLong(key, -1L)
            if (stored > 0L) return stored
            val created = System.currentTimeMillis() / 1000L - initialOffsetSeconds
            prefs.edit().putLong(key, created).apply()
            return created
        }
        listOf(
            Proposal("demo-housing", "Propuesta de ejemplo: vivienda asequible",
                "Ejemplo ficticio para probar la aplicación. No corresponde a una iniciativa parlamentaria real.",
                "Vivienda", "Datos de demostración", persistedStart("start_housing", 30 * 60L)),
            Proposal("demo-transport", "Propuesta de ejemplo: transporte público",
                "Ejemplo ficticio con descripción, categoría y ventana de participación.",
                "Transporte", "Datos de demostración", persistedStart("start_transport", 20 * 60L)),
            Proposal("demo-closed", "Propuesta de ejemplo: conciliación",
                "Esta propuesta ficticia sirve para mostrar el estado de una votación cerrada.",
                "Trabajo", "Datos de demostración", persistedStart("start_closed", 4 * 3600L)),
            Proposal("demo-upcoming", "Propuesta de ejemplo: espacios verdes",
                "Ejemplo ficticio de una votación que todavía no ha comenzado.",
                "Medio ambiente", "Datos de demostración", persistedStart("start_upcoming", -15 * 60L))
        )
    }

    var votes by remember {
        mutableStateOf(loadVotes(prefs.getString("votes", "{}") ?: "{}"))
    }
    var page by remember { mutableStateOf("propuestas") }
    var query by remember { mutableStateOf("") }
    var filter by remember { mutableStateOf("Todas") }
    var selected by remember { mutableStateOf<Proposal?>(null) }
    var pendingVote by remember { mutableStateOf<Vote?>(null) }
    var infoOpen by remember { mutableStateOf(false) }
    var clearDialog by remember { mutableStateOf(false) }

    fun persist(updated: Map<String, Vote>) {
        val json = JSONObject()
        updated.forEach { (id, vote) -> json.put(id, vote.name) }
        prefs.edit().putString("votes", json.toString()).apply()
        votes = updated
    }

    MaterialTheme(colorScheme = lightColorScheme(
        primary = Color(0xFF174A7E),
        secondary = Color(0xFF356B9A),
        background = Color(0xFFF5F7FA),
        surface = Color.White
    )) {
        Scaffold(
            topBar = {
                TopAppBar(
                    title = {
                        Column {
                            Text("Voz Ciudadana", fontWeight = FontWeight.Bold)
                            Text("Prototipo de participación", fontSize = 12.sp)
                        }
                    },
                    actions = { TextButton(onClick = { infoOpen = true }) { Text("Info") } }
                )
            },
            bottomBar = {
                NavigationBar {
                    NavigationBarItem(
                        selected = page == "propuestas",
                        onClick = { page = "propuestas"; selected = null },
                        icon = { Text("▤", fontSize = 20.sp) }, label = { Text("Propuestas") }
                    )
                    NavigationBarItem(
                        selected = page == "historial",
                        onClick = { page = "historial"; selected = null },
                        icon = { Text("✓", fontSize = 20.sp) }, label = { Text("Mis votos") }
                    )
                    NavigationBarItem(
                        selected = page == "cuenta",
                        onClick = { page = "cuenta"; selected = null },
                        icon = { Text("●", fontSize = 20.sp) }, label = { Text("Cuenta") }
                    )
                }
            }
        ) { innerPadding ->
            // All screens share the Scaffold inset so content cannot sit behind navigation bars.
            Box(Modifier.fillMaxSize().padding(innerPadding)) {
                when {
                    selected != null -> ProposalDetail(
                        proposal = selected!!,
                        now = now,
                        vote = votes[selected!!.id],
                        onBack = { selected = null },
                        onChoose = { choice ->
                            val p = selected!!
                            if (p.isOpen(now) && votes[p.id] == null) pendingVote = choice
                        }
                    )
                    page == "historial" -> HistoryScreen(proposals, votes)
                    page == "cuenta" -> AccountScreen(onClear = { clearDialog = true })
                    else -> ProposalList(
                        proposals = proposals, votes = votes, now = now,
                        query = query, onQuery = { query = it },
                        filter = filter, onFilter = { filter = it },
                        onSelect = { selected = it }
                    )
                }
            }
        }

        if (pendingVote != null && selected != null) {
            AlertDialog(
                onDismissRequest = { pendingVote = null },
                title = { Text("Confirmar voto") },
                text = { Text("¿Confirmas «${pendingVote!!.label}»? En esta demo solo se permite un voto local por propuesta y no se puede cambiar después.") },
                confirmButton = {
                    TextButton(onClick = {
                        val p = selected!!
                        val choice = pendingVote!!
                        if (p.isOpen(now) && votes[p.id] == null) persist(votes + (p.id to choice))
                        pendingVote = null
                    }) { Text("Confirmar voto") }
                },
                dismissButton = { TextButton(onClick = { pendingVote = null }) { Text("Cancelar") } }
            )
        }
        if (infoOpen) {
            AlertDialog(
                onDismissRequest = { infoOpen = false },
                title = { Text("Acerca de esta demo") },
                text = { Text("Las propuestas y el contador son de demostración. Los votos se guardan únicamente en este dispositivo. No se envían al Congreso, no verifican identidad y no tienen validez oficial. No introduzcas DNI, contraseñas ni datos personales.") },
                confirmButton = { TextButton(onClick = { infoOpen = false }) { Text("Entendido") } }
            )
        }
        if (clearDialog) {
            AlertDialog(
                onDismissRequest = { clearDialog = false },
                title = { Text("Borrar votos de este dispositivo") },
                text = { Text("Esto elimina todos los votos guardados localmente en este dispositivo. No se puede deshacer y no afecta a ningún registro oficial.") },
                confirmButton = {
                    TextButton(onClick = {
                        persist(emptyMap())
                        clearDialog = false
                    }) { Text("Borrar votos") }
                },
                dismissButton = { TextButton(onClick = { clearDialog = false }) { Text("Cancelar") } }
            )
        }
    }
}

@Composable
private fun ProposalList(
    proposals: List<Proposal>, votes: Map<String, Vote>, now: Long,
    query: String, onQuery: (String) -> Unit, filter: String,
    onFilter: (String) -> Unit, onSelect: (Proposal) -> Unit
) {
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
        Spacer(Modifier.height(8.dp))
        Card(colors = CardDefaults.cardColors(containerColor = Color(0xFFEAF2FB))) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Tu opinión cuenta", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text("Explora propuestas ficticias y prueba el flujo de participación.")
                Text("Esta versión no está conectada al Congreso.", fontSize = 12.sp, color = Color(0xFF4A5D72))
            }
        }
        Spacer(Modifier.height(10.dp))
        OutlinedTextField(
            value = query, onValueChange = onQuery, modifier = Modifier.fillMaxWidth(),
            singleLine = true, label = { Text("Buscar propuestas") },
            placeholder = { Text("Vivienda, transporte…") }
        )
        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            listOf("Todas", "Abiertas", "Cerradas", "Votadas").forEach { item ->
                FilterChip(selected = filter == item, onClick = { onFilter(item) }, label = { Text(item) })
            }
        }
        LazyColumn(verticalArrangement = Arrangement.spacedBy(12.dp), contentPadding = PaddingValues(top = 4.dp, bottom = 16.dp)) {
            val shown = proposals.filter { p ->
                val matches = (p.title + p.summary + p.category).contains(query, ignoreCase = true)
                val state = when (filter) {
                    "Abiertas" -> p.isOpen(now)
                    "Cerradas" -> p.isClosed(now)
                    "Votadas" -> votes.containsKey(p.id)
                    else -> true
                }
                matches && state
            }
            items(shown, key = { it.id }) { p ->
                ProposalCard(p, now, votes[p.id]) { onSelect(p) }
            }
            if (shown.isEmpty()) item { Text("No hay propuestas que coincidan con esos filtros.", Modifier.padding(12.dp)) }
        }
    }
}

@Composable
private fun ProposalCard(p: Proposal, now: Long, vote: Vote?, onClick: () -> Unit) {
    Card(onClick = onClick, modifier = Modifier.fillMaxWidth(), shape = RoundedCornerShape(18.dp)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                val stateLabel = when {
                    p.isUpcoming(now) -> "PRÓXIMA · DEMO"
                    p.isOpen(now) -> "ABIERTA · DEMO"
                    else -> "CERRADA · DEMO"
                }
                Text(stateLabel,
                    color = if (p.isOpen(now)) Color(0xFF176B4D) else Color(0xFF6B7280),
                    fontWeight = FontWeight.Bold, fontSize = 11.sp)
                Spacer(Modifier.weight(1f))
                Text(p.category, fontSize = 12.sp, color = Color(0xFF526477))
            }
            Text(p.title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Text(p.summary, style = MaterialTheme.typography.bodyMedium, maxLines = 3)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(when {
                    now < p.startsAt -> "Empieza en ${formatTime(p.startsAt - now)}"
                    p.isOpen(now) -> "Quedan ${formatTime(p.remaining(now))}"
                    else -> "Plazo finalizado"
                }, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.weight(1f))
                Text(vote?.let { "Tu voto: ${it.label}" } ?: "Ver →",
                    fontSize = 12.sp, color = Color(0xFF174A7E), fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
private fun ProposalDetail(
    proposal: Proposal, now: Long, vote: Vote?,
    onBack: () -> Unit, onChoose: (Vote) -> Unit
) {
    Column(
        Modifier.fillMaxSize().padding(horizontal = 16.dp).verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(14.dp)
    ) {
        TextButton(onClick = onBack) { Text("← Volver a propuestas") }
        Text(when {
            proposal.isUpcoming(now) -> "VOTACIÓN PRÓXIMA · DEMO"
            proposal.isOpen(now) -> "VOTACIÓN ABIERTA · DEMO"
            else -> "VOTACIÓN CERRADA · DEMO"
        }, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold)
        Text(proposal.title, style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        Text(proposal.summary)
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Información", fontWeight = FontWeight.Bold)
                Text("Categoría: ${proposal.category}")
                Text("Fuente: ${proposal.source}")
                Text("Plazo previsto: 3 horas desde el inicio.")
                Text("Estado: ${when {
                    proposal.isUpcoming(now) -> "próxima"
                    proposal.isOpen(now) -> "abierta"
                    else -> "cerrada"
                }}")
                Text(when {
                    proposal.isUpcoming(now) -> "Empieza en: ${formatTime(proposal.startsAt - now)}"
                    proposal.isOpen(now) -> "Tiempo restante: ${formatTime(proposal.remaining(now))}"
                    else -> "Plazo finalizado"
                })
            }
        }
        if (vote != null) {
            Card(colors = CardDefaults.cardColors(containerColor = Color(0xFFEAF2FB))) {
                Column(Modifier.padding(16.dp)) {
                    Text("Voto local registrado", fontWeight = FontWeight.Bold)
                    Text(vote.label)
                    Text("No se puede cambiar en esta demo.", fontSize = 12.sp)
                }
            }
        } else if (proposal.isOpen(now)) {
            Text("Emite tu voto", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Vote.entries.forEach { choice ->
                OutlinedButton(onClick = { onChoose(choice) }, modifier = Modifier.fillMaxWidth()) { Text(choice.label) }
            }
        } else {
            Text(if (proposal.isUpcoming(now)) "La votación todavía no ha empezado."
                else "El plazo de esta propuesta ha finalizado; ya no puedes votar.")
            Text("No se muestran resultados porque esta demo no recoge votos de otros ciudadanos.")
        }
        Text("Los votos guardados en este móvil no equivalen a resultados ciudadanos.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Spacer(Modifier.height(12.dp))
    }
}

@Composable
private fun HistoryScreen(proposals: List<Proposal>, votes: Map<String, Vote>) {
    Column(Modifier.fillMaxSize().padding(16.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Mis votos", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        Text("Historial guardado en este dispositivo; no se sincroniza con otros usuarios.")
        val cast = proposals.filter { votes.containsKey(it.id) }
        if (cast.isEmpty()) Text("Todavía no has votado en ninguna propuesta.")
        cast.forEach { p ->
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp)) {
                    Text(p.title, fontWeight = FontWeight.SemiBold)
                    Text("Tu voto: ${votes[p.id]?.label}")
                }
            }
        }
    }
}

@Composable
private fun AccountScreen(onClear: () -> Unit) {
    Column(Modifier.fillMaxSize().padding(16.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text("Cuenta ciudadana", style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
        Text("La cuenta real todavía no está activada.")
        Text("No introduzcas tu DNI, contraseña ni correo en esta demo.")
        Text("Para producción se necesita verificación de identidad, recuperación segura de acceso y un servidor protegido.")
        OutlinedButton(onClick = onClear, modifier = Modifier.fillMaxWidth()) { Text("Borrar votos de este dispositivo") }
    }
}

private fun loadVotes(raw: String): Map<String, Vote> = runCatching {
    val obj = JSONObject(raw)
    buildMap {
        obj.keys().forEach { key -> runCatching { put(key, Vote.valueOf(obj.getString(key))) } }
    }
}.getOrDefault(emptyMap())

private fun formatTime(seconds: Long): String {
    val s = seconds.coerceAtLeast(0L)
    return "%02d:%02d:%02d".format(java.util.Locale.ROOT, s / 3600, (s % 3600) / 60, s % 60)
}
