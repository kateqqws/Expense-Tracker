# Expense Tracker — Блокнот витрат + AI

Android-застосунок для обліку доходів і витрат. Він пропонує категорію за описом покупки, показує баланс і денний ліміт, отримує пораду Gemini та зберігає історію. Під час відсутності зв’язку операцію можна зберегти на телефоні й надіслати вручну пізніше.

## Підсумкова версія. Лабораторна №7

У цій версії перевіряємо наявний сценарій. Користувач додає тестову витрату на трамвай, підтверджує запропоновану категорію «Транспорт», зберігає операцію та відкриває її в історії.

- [Функціональні перевірки, оцінювання та протокол здачі](docs/LAB7_TEST_REPORT.md)
- [План захисту на 8 хвилин](docs/LAB7_DEMO.md)
- [Архітектура, API та відомі обмеження](KNOWLEDGE_BASE.md)
- [Архітектурний рефакторинг №5](README_LAB5.md) і [підбір категорії №6](README_LAB6.md)

## Вимоги

| Компонент | Вимоги цього проєкту |
|---|---|
| Android | Android Studio, платформа SDK API 37 для компіляції, Pixel 8 API 37 для демонстрації. Мінімальна версія застосунку — API 24. |
| Збірка | Використовуйте Gradle Wrapper із репозиторію. У проєкті вказано Gradle 9.6.0, Android Gradle Plugin 9.5.2 та Java 25 для Gradle daemon. |
| Backend | Python 3.12 або новіший, FastAPI й залежності з `backend/requirements-test.txt`. |
| Реальний AI | Gemini Developer API, доступ до моделі `gemini-3.1-flash-lite`, інтернет на комп’ютері із сервером та чинний ключ. Модель викликається з backend. |
| Тестовий AI | `mock` відтворює категорії за ключовими словами й генерує тестову пораду. Працює локально без ключа. |

Зразок змінних без ключа є в [lab7.env.example](backend/lab7.env.example). Параметри задаються в терміналі, де запускається сервер.

## 1. Запуск backend у Windows

У першому терміналі VS Code відкрийте корінь репозиторію. Створіть середовище або використайте наявний Python із папки `D:\expense-api\venv\Scripts\python.exe`. Закрийте попередній Uvicorn через Ctrl+C, якщо він займає порт 8000.

```powershell
cd D:\Expense-Tracker-GitHub\backend
py -3 -m venv .venv
$pythonLab7 = ".\.venv\Scripts\python.exe"
& $pythonLab7 -m pip install -r requirements-test.txt
& $pythonLab7 -m unittest discover -s tests -v
```

Очікується `Ran 17 tests` і `OK`. Для демонстрації створіть окрему навчальну базу та запустіть сервер із реальним AI:

```powershell
$env:AI_PROVIDER = "gemini"
$env:EXPENSE_DB = Join-Path $env:TEMP ("expense-lab7-" + [guid]::NewGuid() + ".sqlite3")
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'Ключ Gemini' -AsSecureString)).Password
& $pythonLab7 -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Дочекайтеся повідомлення `Uvicorn running on http://127.0.0.1:8000`. На комп’ютері відкрийте [Swagger](http://127.0.0.1:8000/docs) і перевірте наявність `POST /api/category/suggest` та `POST /api/transaction`.

## 2. Підключення емулятора та інсталяція APK

1. В Android Studio відкрийте папку `android/` та запустіть Pixel 8. У **Tools → SDK Manager** знайдіть шлях **Android SDK Location**.
2. У другому терміналі VS Code встановіть перенаправлення. Замість прикладу вкажіть свій шлях до SDK:

   ```powershell
   $sdk = "D:\User\SDK"
   $adb = Join-Path $sdk "platform-tools\adb.exe"
   & $adb -e reverse tcp:8000 tcp:8000
   & $adb -e reverse --list
   ```

   Android звертається до `http://127.0.0.1:8000/`. Команда ADB передає цей порт на backend комп’ютера. Після перезапуску емулятора повторіть перенаправлення.
3. В Android Studio зберіть **debug APK** через **Build → Generate App Bundles or APKs → Generate APKs**. Альтернативно в терміналі проєкту Android виконайте:

   ```powershell
   cd D:\Expense-Tracker-GitHub\android
   .\gradlew.bat :app:assembleDebug
   ```

4. Встановіть зібраний APK на запущений емулятор:

   ```powershell
   cd D:\Expense-Tracker-GitHub\android
   $apk = ".\app\build\outputs\apk\debug\app-debug.apk"
   & $adb -e install -r $apk
   & $adb -e shell am start -n com.example.lab1helloworld/.MainActivity
   Get-FileHash -Algorithm SHA256 $apk
   ```

   Запишіть `Success`, SHA-256 APK, модель емулятора та версію Android у звіт. Якщо Android повідомляє про несумісний підпис уже встановленого застосунку, використайте чистий тестовий емулятор. Видалення наявного застосунку стирає локальну історію.

Такий самий `adb reverse` працює з підключеним через USB телефоном. Для одного телефона замініть `-e` на `-d` і заздалегідь дозвольте USB debugging на пристрої.

## 3. Перевірка AI та демонстрація

Для автоматичного оцінювання спочатку запустіть сервер з окремою **свіжою** базою, як у кроці 1. Запускайте оцінювання до ручного внесення операцій. У другому терміналі виконайте:

```powershell
cd D:\Expense-Tracker-GitHub\backend
.\.venv\Scripts\python.exe -u -X utf8 checks/evaluate_lab7.py --mode gemini --test-db --pause 5 --output ..\docs\LAB7_gemini_results.md
```

Скрипт перевіряє 15 описів для підбору категорії та записує п’ять синтетичних операцій для перевірки попередньої функції. Звіт містить очікування, відповіді, час і статус кожного прикладу. Файл попереднього запуску зберігається. Для повтору задайте іншу назву файлу та нову тестову базу. Для запуску з `mock` перезапустіть сервер із `$env:AI_PROVIDER = "mock"` та вкажіть `--mode mock` у команді оцінювання.

Після оцінювання створіть іншу свіжу базу для скриншотів, якщо хочете показати залишок від нуля. Встановіть APK, перевірте основний сценарій з Gemini та виконайте перевірки зі [звіту](docs/LAB7_TEST_REPORT.md).

## Версія для здачі

Після перевірки закомітьте код, README, базу знань і протоколи. Позначте фінальний коміт тегом `lab7-final` та завантажте його на GitHub. APK передайте окремим файлом разом із SHA-256 і посиланням на коміт або тег. Ключ Gemini залишається у змінній середовища backend.
