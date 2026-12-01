package com.example.lab1helloworld

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper

data class HistoryItem(
    val id: Long,
    val createdAt: Long,
    val type: String,
    val amount: Double,
    val category: String,
    val comment: String,
    val income: Double,
    val expense: Double,
    val balance: Double,
    val dailyLimit: Double,
    val advice: String,
    val status: String,
    val requestId: String?,
    val receivedAt: Long?
)

class HistoryStore private constructor(context: Context) :
    SQLiteOpenHelper(context, "expense_history.db", null, 2) {

    companion object {
        @Volatile
        private var instance: HistoryStore? = null

        fun get(context: Context): HistoryStore =
            instance ?: synchronized(this) {
                instance ?: HistoryStore(context.applicationContext).also {
                    instance = it
                }
            }
    }

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(
            """
            CREATE TABLE history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at INTEGER NOT NULL,
                tx_type TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                comment TEXT NOT NULL,
                income REAL NOT NULL,
                expense REAL NOT NULL,
                balance REAL NOT NULL,
                daily_limit REAL NOT NULL,
                advice TEXT NOT NULL,
                status TEXT NOT NULL,
                request_id TEXT,
                received_at INTEGER
            )
            """.trimIndent()
        )
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        if (oldVersion < 2) {
            db.execSQL("ALTER TABLE history ADD COLUMN request_id TEXT")
            db.execSQL("ALTER TABLE history ADD COLUMN received_at INTEGER")
            db.execSQL("UPDATE history SET received_at = created_at WHERE status = 'Готово'")
        }
    }

    fun add(request: TransactionRequest, result: SummaryResponse) {
        val values = ContentValues().apply {
            put("created_at", System.currentTimeMillis())
            put("tx_type", request.txType)
            put("amount", request.amount)
            put("category", request.category)
            put("comment", request.comment)
            put("income", result.totalIncome)
            put("expense", result.totalExpense)
            put("balance", result.monthlyBalance)
            put("daily_limit", result.dailyLimit)
            put("advice", result.aiAdvice)
            put("status", "Готово")
            put("received_at", System.currentTimeMillis())
        }
        writableDatabase.insertOrThrow("history", null, values)
    }

    fun enqueue(request: TransactionRequest) {
        val values = ContentValues().apply {
            put("request_id", java.util.UUID.randomUUID().toString())
            put("created_at", System.currentTimeMillis())
            put("tx_type", request.txType)
            put("amount", request.amount)
            put("category", request.category)
            put("comment", request.comment)
            // Version 1 requires these columns. Only completed rows display results.
            for (column in listOf("income", "expense", "balance", "daily_limit")) put(column, 0.0)
            put("advice", "")
            put("status", "Очікує")
        }
        writableDatabase.insertOrThrow("history", null, values)
    }

    fun finish(id: Long, result: SummaryResponse) {
        val values = ContentValues().apply {
            put("income", result.totalIncome)
            put("expense", result.totalExpense)
            put("balance", result.monthlyBalance)
            put("daily_limit", result.dailyLimit)
            put("advice", result.aiAdvice)
            put("received_at", System.currentTimeMillis())
            put("status", "Готово")
        }
        check(writableDatabase.update("history", values, "id = ?", arrayOf(id.toString())) == 1)
    }

    fun markError(id: Long) {
        val values = ContentValues().apply { put("status", "Помилка") }
        writableDatabase.update("history", values, "id = ? AND status != 'Готово'", arrayOf(id.toString()))
    }

    private fun readItems(
        selection: String? = null,
        arguments: Array<String>? = null
    ): List<HistoryItem> {
        val columns = arrayOf(
            "id", "created_at", "tx_type", "amount", "category", "comment",
            "income", "expense", "balance", "daily_limit", "advice", "status", "request_id", "received_at"
        )
        return readableDatabase.query(
            "history", columns, selection, arguments,
            null, null, "created_at DESC, id DESC"
        ).use { cursor ->
            buildList {
                while (cursor.moveToNext()) {
                    add(
                        HistoryItem(
                            cursor.getLong(0), cursor.getLong(1),
                            cursor.getString(2), cursor.getDouble(3),
                            cursor.getString(4), cursor.getString(5),
                            cursor.getDouble(6), cursor.getDouble(7),
                            cursor.getDouble(8), cursor.getDouble(9),
                            cursor.getString(10), cursor.getString(11), cursor.getString(12),
                            if (cursor.isNull(13)) null else cursor.getLong(13)
                        )
                    )
                }
            }
        }
    }

    fun getAll(): List<HistoryItem> = readItems()

    fun getById(id: Long): HistoryItem? =
        readItems("id = ?", arrayOf(id.toString())).firstOrNull()

    fun delete(id: Long) {
        writableDatabase.delete("history", "id = ?", arrayOf(id.toString()))
    }
}