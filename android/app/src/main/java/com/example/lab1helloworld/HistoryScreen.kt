package com.example.lab1helloworld

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.text.DateFormat
import java.util.Date
import java.util.Locale

private fun money(value: Double): String =
    String.format(Locale.forLanguageTag("uk-UA"), "%.2f грн", value)

private fun dateText(time: Long): String =
    DateFormat.getDateTimeInstance().format(Date(time))

private fun typeText(type: String): String =
    if (type == "income") "Дохід" else "Витрата"

@Composable
fun HistoryScreen(
    store: HistoryStore,
    onClose: () -> Unit,
    modifier: Modifier = Modifier
) {
    var selectedId by rememberSaveable { mutableStateOf<Long?>(null) }
    var records by remember { mutableStateOf(emptyList<HistoryItem>()) }
    var selected by remember { mutableStateOf<HistoryItem?>(null) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf<String?>(null) }
    var confirmDelete by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf(false) }
    var sending by remember { mutableStateOf(false) }
    var sendMessage by remember(selectedId) { mutableStateOf<String?>(null) }
    var revision by remember { mutableIntStateOf(0) }
    val scope = rememberCoroutineScope()

    fun goBack() {
        if (selectedId == null) onClose() else selectedId = null
    }

    BackHandler { if (!deleting && !sending) goBack() }

    LaunchedEffect(selectedId, revision) {
        loading = true
        error = null
        selected = null
        try {
            val id = selectedId
            if (id == null) {
                records = withContext(Dispatchers.IO) { store.getAll() }
            } else {
                selected = withContext(Dispatchers.IO) { store.getById(id) }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = "Не вдалося прочитати локальну історію."
        } finally {
            loading = false
        }
    }

    Column(
        modifier = modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        TextButton(onClick = { goBack() }, enabled = !deleting && !sending) {
            Text(if (selectedId == null) "← До форми" else "← До історії")
        }

        Text(
            if (selectedId == null) "Історія операцій" else "Деталі операції",
            style = MaterialTheme.typography.headlineSmall
        )

        if (loading) {
            CircularProgressIndicator()
        } else if (error != null) {
            Text(error.orEmpty())
        } else if (selectedId == null) {
            if (records.isEmpty()) {
                Text("Історія порожня. Тут з’являться збережені операції.")
            } else {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    items(records, key = { it.id }) { item ->
                        Card(
                            modifier = Modifier.fillMaxWidth().clickable {
                                selectedId = item.id
                            }
                        ) {
                            Column(Modifier.padding(12.dp)) {
                                Text("${typeText(item.type)} · ${money(item.amount)}")
                                Text(item.category)
                                if (item.status == "Готово") Text("Залишок: ${money(item.balance)}")
                                Text("${dateText(item.createdAt)} · ${item.status}")
                            }
                        }
                    }
                }
            }
        } else {
            val item = selected
            if (item == null) {
                Text("Запис не знайдено.")
            } else {
                Column(
                    modifier = Modifier.verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text("Запис №${item.id} · ${if (sending) "Надсилається" else item.status}")
                    Text(dateText(item.createdAt))
                    Text("Тип: ${typeText(item.type)}")
                    Text("Сума: ${money(item.amount)}")
                    Text("Категорія: ${item.category}")
                    Text("Коментар: ${item.comment.ifBlank { "—" }}")
                    HorizontalDivider()
                    if (item.status == "Готово") {
                        item.receivedAt?.let { Text("Результат отримано: ${dateText(it)}") }
                        Text("Доходи: ${money(item.income)}")
                        Text("Витрати: ${money(item.expense)}")
                        Text("Залишок: ${money(item.balance)}")
                        Text("Ліміт на день: ${money(item.dailyLimit)}")
                        Text("AI-порада: ${item.advice}")
                    } else {
                        sendMessage?.let { Text(it) }
                        Button(
                            enabled = !sending && !deleting,
                            onClick = {
                                if (sending) return@Button
                                sending = true
                                sendMessage = null
                                scope.launch {
                                    try {
                                        val request = TransactionRequest(item.type, item.amount,
                                            item.category, item.comment, requireNotNull(item.requestId))
                                        val json = ApiClient.api.sendTransaction(request)
                                        check(json.get("request_id")?.asString == request.requestId)
                                        val result = parseSummary(json)
                                        if (json.get("ai_ready")?.asBoolean == true) {
                                            withContext(Dispatchers.IO) { store.finish(item.id, result) }
                                        } else {
                                            withContext(Dispatchers.IO) { store.markError(item.id) }
                                            sendMessage = "Сервер врахував суму. Порада недоступна. Можна повторити."
                                        }
                                    } catch (e: CancellationException) {
                                        throw e
                                    } catch (e: Exception) {
                                        sendMessage = "Результат не підтверджено. Перевірте зв’язок і повторіть."
                                        try {
                                            withContext(Dispatchers.IO) { store.markError(item.id) }
                                        } catch (dbError: android.database.sqlite.SQLiteException) {
                                            sendMessage = "Перевірте зв’язок і вільне місце на пристрої."
                                        }
                                    } finally {
                                        revision++
                                        sending = false
                                    }
                                }
                            }
                        ) { Text(if (sending) "Надсилається…" else "Надіслати") }
                    }
                    OutlinedButton(
                        onClick = { confirmDelete = true },
                        enabled = !deleting && !sending
                    ) {
                        Text("Видалити запис")
                    }
                }
            }
        }
    }

    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { if (!deleting && !sending) confirmDelete = false },
            title = { Text("Видалити запис з історії?") },
            text = { Text("Запис буде видалено з цього пристрою.") },
            dismissButton = {
                TextButton(
                    onClick = { confirmDelete = false },
                    enabled = !deleting && !sending
                ) { Text("Скасувати") }
            },
            confirmButton = {
                TextButton(
                    enabled = !deleting && !sending,
                    onClick = {
                        val id = selectedId
                        if (id != null) {
                            deleting = true
                            scope.launch {
                                try {
                                    withContext(Dispatchers.IO) { store.delete(id) }
                                    selectedId = null
                                } catch (e: CancellationException) {
                                    throw e
                                } catch (e: Exception) {
                                    error = "Не вдалося видалити запис."
                                } finally {
                                    deleting = false
                                    confirmDelete = false
                                }
                            }
                        }
                    }
                ) { Text("Видалити") }
            }
        )
    }
}