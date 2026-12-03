package com.example.lab1helloworld

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.example.lab1helloworld.ui.theme.Lab1HelloWorldTheme
import com.google.gson.annotations.SerializedName
import kotlinx.coroutines.launch
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Body
import retrofit2.http.POST
import android.database.sqlite.SQLiteException
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.platform.LocalContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

// --- Моделі даних ---
data class TransactionRequest(
    @SerializedName("tx_type") val txType: String,
    val amount: Double,
    val category: String,
    val comment: String,
    @SerializedName("request_id") val requestId: String? = null
)

data class SummaryResponse(
    @SerializedName("total_income") val totalIncome: Double,
    @SerializedName("total_expense") val totalExpense: Double,
    @SerializedName("monthly_balance") val monthlyBalance: Double,
    @SerializedName("daily_limit") val dailyLimit: Double,
    @SerializedName("ai_advice") val aiAdvice: String
)

// --- Retrofit API ---
interface ExpenseApi {
    @POST("api/category/suggest")
    suspend fun suggestCategory(@Body request: CategoryRequest): CategoryResponse

    @POST("api/transaction")
    suspend fun sendTransaction(@Body request: TransactionRequest): com.google.gson.JsonObject
}
internal fun parseSummary(json: com.google.gson.JsonObject): SummaryResponse {
    fun number(name: String): Double {
        val field = json.get(name)
        require(field != null && field.isJsonPrimitive && field.asJsonPrimitive.isNumber)
        return field.asDouble.also { require(it.isFinite()) }
    }

    val adviceField = json.get("ai_advice")
    require(
        adviceField != null &&
                adviceField.isJsonPrimitive &&
                adviceField.asJsonPrimitive.isString
    )
    val advice = adviceField.asString.trim()
    require(advice.isNotEmpty())

    return SummaryResponse(
        totalIncome = number("total_income"),
        totalExpense = number("total_expense"),
        monthlyBalance = number("monthly_balance"),
        dailyLimit = number("daily_limit"),
        aiAdvice = advice
    )
}
object ApiClient {
    private const val BASE_URL = "http://127.0.0.1:8000/"
    val api: ExpenseApi by lazy {
        Retrofit.Builder()
            .baseUrl(BASE_URL)
            .client(
                okhttp3.OkHttpClient.Builder()
                    .readTimeout(35, java.util.concurrent.TimeUnit.SECONDS)
                    .build()
            )
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(ExpenseApi::class.java)
    }
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            Lab1HelloWorldTheme {
                Scaffold(modifier = Modifier.fillMaxSize()) { innerPadding ->
                    ExpenseTrackerScreen(modifier = Modifier.padding(innerPadding))
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ExpenseTrackerScreen(modifier: Modifier = Modifier) {
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val historyStore = remember(context) { HistoryStore.get(context) }
    var showHistory by rememberSaveable { mutableStateOf(false) }

    var txType by remember { mutableStateOf("expense") }
    var amountText by remember { mutableStateOf("") }
    var selectedCategory by remember { mutableStateOf("Продукти") }
    var commentText by remember { mutableStateOf("") }

    var isLoading by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf<String?>(null) }
    var summary by remember { mutableStateOf<SummaryResponse?>(null) }

    var queueNotice by remember { mutableStateOf<String?>(null) }

    val categories = listOf("Продукти", "Транспорт", "Житло", "Розваги", "Зарплата")
    if (showHistory) {
        HistoryScreen(
            store = historyStore,
            onClose = { showHistory = false },
            modifier = modifier
        )
        return
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = "Блокнот витрат + AI",
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold
        )

        OutlinedButton(
            onClick = { showHistory = true },
            enabled = !isLoading
        ) {
            Text("Історія операцій")
        }
        // Вибір типу операції: Витрата / Дохід
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(
                selected = txType == "expense",
                onClick = { txType = "expense" },
                label = { Text("Витрата") }
            )
            FilterChip(
                selected = txType == "income",
                onClick = { txType = "income" },
                label = { Text("Дохід") }
            )
        }

        // Поле суми
        OutlinedTextField(
            value = amountText,
            onValueChange = { amountText = it },
            label = { Text("Сума (грн)") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            modifier = Modifier.fillMaxWidth(),
            singleLine = true
        )

        // Вибір категорії (чіпси)
        Text("Категорія:", style = MaterialTheme.typography.labelLarge)
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            categories.take(3).forEach { cat ->
                FilterChip(
                    selected = selectedCategory == cat,
                    onClick = { selectedCategory = cat },
                    label = { Text(cat) }
                )
            }
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(6.dp)
        ) {
            categories.drop(3).forEach { cat ->
                FilterChip(
                    selected = selectedCategory == cat,
                    onClick = { selectedCategory = cat },
                    label = { Text(cat) }
                )
            }
        }

        // Коментар
        OutlinedTextField(
            value = commentText,
            onValueChange = { commentText = it },
            label = { Text(if (txType == "expense") "Опис витрати (необов’язково)" else "Коментар (необов’язково)") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true
        )

        if (txType == "expense") {
            key(commentText) {
                CategorySuggestion(
                    description = commentText,
                    enabled = !isLoading,
                    onApply = { selectedCategory = it }
                )
            }
        }

        // Кнопка відправки на Backend
        Button(
            onClick = {
                val amount = amountText.replace(",", ".").toDoubleOrNull()
                if (isLoading) return@Button
                queueNotice = null
                if (amount == null || !amount.isFinite() || amount <= 0.0) {
                    errorMessage = "Введіть коректну суму більше 0"
                    return@Button
                }
                errorMessage = null
                isLoading = true

                val request = TransactionRequest(
                    txType, amount, selectedCategory, commentText,
                    java.util.UUID.randomUUID().toString()
                )
                scope.launch {
                    try {
                        val id = withContext(Dispatchers.IO) { historyStore.enqueue(request) }
                        amountText = ""
                        commentText = ""
                        try {
                            val json = ApiClient.api.sendTransaction(request)
                            check(json.get("request_id")?.asString == request.requestId)
                            val result = parseSummary(json)
                            summary = result
                            if (json.get("ai_ready")?.asBoolean == true) {
                                withContext(Dispatchers.IO) { historyStore.finish(id, result) }
                            } else {
                                withContext(Dispatchers.IO) { historyStore.markError(id) }
                                queueNotice = "Суму враховано. Для отримання поради відкрийте запис №$id в історії та натисніть «Надіслати»."
                            }
                        } catch (e: kotlinx.coroutines.CancellationException) {
                            throw e
                        } catch (e: SQLiteException) {
                            throw e
                        } catch (e: Exception) {
                            withContext(Dispatchers.IO) { historyStore.markError(id) }
                            errorMessage = "Результат не підтверджено. Повторіть із запису №$id в історії."
                        }
                    } catch (e: SQLiteException) {
                        errorMessage = "Помилка локальної бази. Перевірте історію перед повтором."
                    } finally {
                        isLoading = false
                    }
                }
            },
            modifier = Modifier.fillMaxWidth(),
            enabled = !isLoading
        ) {
            Text(if (isLoading) "Обробка..." else "Зберегти та оновити баланс")
        }

        OutlinedButton(
            modifier = Modifier.fillMaxWidth(),
            enabled = !isLoading,
            onClick = {
                if (isLoading) return@OutlinedButton
                val amount = amountText.replace(",", ".").toDoubleOrNull()
                queueNotice = null
                if (amount == null || !amount.isFinite() || amount <= 0) {
                    errorMessage = "Введіть коректну суму більше 0"
                    return@OutlinedButton
                }
                val draft = TransactionRequest(txType, amount, selectedCategory, commentText)
                errorMessage = null
                isLoading = true
                scope.launch {
                    try {
                        withContext(Dispatchers.IO) { historyStore.enqueue(draft) }
                        amountText = ""
                        commentText = ""
                        queueNotice = "Збережено на телефоні. Відкрийте історію для надсилання."
                    } catch (e: SQLiteException) {
                        errorMessage = "Не вдалося зберегти операцію на телефоні."
                    } finally {
                        isLoading = false
                    }
                }
            }
        ) { Text("Зберегти для надсилання") }
        queueNotice?.let { Text(it) }

        // Індикатор завантаження
        if (isLoading) {
            CircularProgressIndicator(modifier = Modifier.align(Alignment.CenterHorizontally))
        }

        // Відображення помилки
        errorMessage?.let { err ->
            Card(
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                modifier = Modifier.fillMaxWidth()
            ) {
                Text(
                    text = err,
                    color = MaterialTheme.colorScheme.onErrorContainer,
                    modifier = Modifier.padding(12.dp)
                )
            }
        }

        // Відображення результату від Backend + AI
        summary?.let { data ->
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant)
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    Text(
                        text = "Загальні доходи: ${data.totalIncome} грн",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Text(
                        text = "Загальні витрати: ${data.totalExpense} грн",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Text(
                        text = "Залишок на місяць: ${data.monthlyBalance} грн",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "Рекомендований ліміт на день: ${data.dailyLimit} грн",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                    Text(
                        text = "AI-порада:",
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.SemiBold
                    )
                    Text(
                        text = data.aiAdvice,
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
            }
        }
    }
}