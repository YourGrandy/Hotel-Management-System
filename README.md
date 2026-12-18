# LoftHouse — Mini Hotel Reservation System

A desktop hotel reservation system built with Python and CustomTkinter.

## Quick Start

Requires Python 3 with Tkinter (tested with Python 3.14).

```bash
git clone https://github.com/YourGrandy/Hotel-Management-System.git
cd Hotel-Management-System
python -m venv .venv
.venv\Scripts\activate          # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Admin login: `Arsenii` / `67`

### Optional Gemini / Groq chat

Jarvis uses Gemini for messages the local command parser does not recognize,
then tries Groq if Gemini is unavailable. Set either or both keys for the
current PowerShell session before starting the app:

```powershell
$env:GEMINI_API_KEY = "your-gemini-api-key"
$env:GROQ_API_KEY = "your-groq-api-key"
python main.py
```

Groq uses the `openai/gpt-oss-20b` chat model. If neither provider is configured
or both are unavailable, Jarvis uses its local responses.

Presentation (optional): `python presentation/launcher.py`
opens the slides in the browser; the button on the last slide starts the app.

---

## 🇬🇧 English

LoftHouse lets guests search for free rooms by dates and number of guests,
book a room, and find, change or cancel their reservation.
The admin panel shows occupancy and revenue for a chosen date
and manages rooms and reservations.
All data is stored in JSON files in `data/`.

## 🇹🇷 Türkçe

LoftHouse ile müşteriler tarih ve kişi sayısına göre boş oda arayabilir,
rezervasyon yapabilir, rezervasyonunu sorgulayabilir, güncelleyebilir veya iptal edebilir.
Yönetici paneli seçilen tarihteki doluluk ve geliri gösterir,
odaları ve rezervasyonları yönetir.
Tüm veriler `data/` klasöründeki JSON dosyalarında saklanır.

## 🇧🇦 Bosanski

LoftHouse omogućava gostima da pretražuju slobodne sobe prema datumima i broju gostiju,
rezervišu sobu te pronađu, izmijene ili otkažu svoju rezervaciju.
Administratorski panel prikazuje popunjenost i prihod za odabrani datum
i upravlja sobama i rezervacijama.
Svi podaci se čuvaju u JSON datotekama u folderu `data/`.

## 🇷🇺 Русский

LoftHouse позволяет гостям искать свободные номера по датам и количеству гостей,
бронировать номер, находить, изменять или отменять своё бронирование.
Панель администратора показывает загрузку и доход на выбранную дату
и позволяет управлять номерами и бронированиями.
Все данные хранятся в JSON-файлах в папке `data/`.

---

## Project Structure

| Folder          | Responsibility                               |
| --------------- | -------------------------------------------- |
| `gui/`          | Screens and reusable widgets                 |
| `services/`     | Business logic, validation, JSON storage     |
| `models/`       | `Room`, `Guest`, `Reservation` classes       |
| `data/`         | JSON data files                              |
| `presentation/` | Project slides and their launcher            |

## Git Commit Convention

This project follows a customized Conventional Commits format
to maintain a clear and consistent development history.

### Commit Types

| Type       | Description                                           |
| ---------- | ----------------------------------------------------- |
| `feat`     | Introduce a new feature                               |
| `fix`      | Fix a bug or incorrect behavior                       |
| `ui`       | Create or improve the user interface                  |
| `refactor` | Improve code structure without changing functionality |
| `style`    | Improve code formatting and readability               |
| `docs`     | Add or update documentation                           |
| `test`     | Add or update tests                                   |
| `chore`    | Update project configuration or dependencies          |
| `assets`   | Add or update images, icons, and other resources      |
