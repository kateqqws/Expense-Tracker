package com.example.lab1helloworld

import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import com.google.gson.annotations.SerializedName
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeout
import retrofit2.HttpException
import java.io.IOException

data class CategoryRequest(@SerializedName("description") val description: String)
data class CategoryResponse(@SerializedName("category") val category: String?)

private sealed interface SuggestionState {
    object Idle : SuggestionState
    object Loading : SuggestionState
    object NoMatch : SuggestionState
    data class Suggested(val label: String) : SuggestionState
    data class Error(val message: String) : SuggestionState
}

private val categoryLabels = mapOf(
    "groceries" to "Продукти",
    "transport" to "Транспорт",
    "housing" to "Житло",
    "entertainment" to "Розваги"
)

@Composable
fun CategorySuggestion(description: String, enabled: Boolean, onApply: (String) -> Unit) {
    var state by remember { mutableStateOf<SuggestionState>(SuggestionState.Idle) }
    val scope = rememberCoroutineScope()

    OutlinedButton(
        enabled = enabled && state != SuggestionState.Loading,
        onClick = {
            if (state == SuggestionState.Loading) return@OutlinedButton
            val text = description.trim()
            if (text.length !in 3..160 || text.none { it.isLetter() }) {
                state = SuggestionState.Error("Введіть опис із літерами (3–160 символів).")
                return@OutlinedButton
            }
            state = SuggestionState.Loading
            scope.launch {
                state = try {
                    val code = withTimeout(16_000) {
                        ApiClient.api.suggestCategory(CategoryRequest(text)).category
                    }
                    val label = code?.let { categoryLabels[it] }
                    when {
                        code == null -> SuggestionState.NoMatch
                        label != null -> SuggestionState.Suggested(label)
                        else -> SuggestionState.Error("Отримано невідому категорію. Спробуйте ще раз.")
                    }
                } catch (error: TimeoutCancellationException) {
                    SuggestionState.Error("Час очікування вичерпано. Спробуйте ще раз.")
                } catch (error: CancellationException) {
                    throw error
                } catch (error: HttpException) {
                    SuggestionState.Error(when (error.code()) {
                        422 -> "Перевірте опис витрати."
                        502 -> "Модель повернула некоректний результат. Спробуйте ще раз."
                        503 -> "AI тимчасово недоступний. Спробуйте ще раз."
                        else -> "Сервер повернув помилку. Спробуйте ще раз."
                    })
                } catch (error: IOException) {
                    SuggestionState.Error("Перевірте з’єднання із сервером і спробуйте ще раз.")
                } catch (error: Exception) {
                    SuggestionState.Error("Не вдалося прочитати результат. Спробуйте ще раз.")
                }
            }
        }
    ) {
        Text(when (state) {
            SuggestionState.Loading -> "Підбираємо категорію…"
            is SuggestionState.Error -> "Спробувати знову"
            else -> "Підібрати категорію"
        })
    }

    when (val result = state) {
        is SuggestionState.Suggested -> TextButton(
            enabled = enabled,
            onClick = {
                onApply(result.label)
                state = SuggestionState.Idle
            }
        ) { Text("Застосувати: ${result.label}") }
        is SuggestionState.Error -> Text(result.message)
        SuggestionState.NoMatch -> Text("Опис неоднозначний. Уточніть його або виберіть категорію вручну.")
        else -> Unit
    }
}
