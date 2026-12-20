# LoftHouse — Project Architecture

## 1. Project Overview

LoftHouse is a desktop hotel reservation management system.

The application provides two main interfaces:

- Customer Panel
- Admin Panel
- Web App on vue.js

The project is developed as a university software project
with an emphasis on object-oriented programming,
maintainability and separation of concerns.

## 2. Technology Stack

- Python
- CustomTkinter
- Tkinter
- Pillow
- Existing local data storage
- Git and GitHub
- FastApi (for app connection to hotel management system)
- Vue.js (for app frontend)
- CSS (for app styles)
- Capacitorjs (for creating a web app)

Do not introduce additional frameworks, databases or
dependencies without explicit approval.

## 3. Architectural Principles

- Separation of concerns
- Single responsibility
- Encapsulation
- Reusability
- Maintainability
- Clear naming
- Minimal coupling
- Simplicity over unnecessary abstraction

The graphical interface must remain independent of
the internal implementation of business logic.

## 4. Project Structure

The following structure describes the intended architecture.
Inspect the repository before assuming that every file exists.

project/
├── main.py
├── gui/
│ ├── welcome.py
│ ├── admin_login.py
│ ├── theme.py
│ ├── widgets.py
│ └── ...
├── services/
│ ├── hotel_system.py (facade)
│ ├── initialization.py
│ ├── reservation_manager.py, room_manager.py, guest_manager.py
│ ├── availability.py, pricing.py, analytics.py
│ ├── reviews.py, support.py, authentication.py
│ ├── storage.py, validators.py
│ └── ...
├── models/
│ └── ...
├── data/
│ └── ...
├── img/
├── tests/
├── app/
├── api/ FastApi here
├── docs/
│ ├── ARCHITECTURE.md
│ └── DESIGN_SYSTEM.md
├── AGENTS.md
├── README.md
└── .gitignore

Do not rename or reorganize existing directories
solely to match this example.

## 5. Module Responsibilities

### main.py

Application entry point.

Responsibilities:

- Initialize the application.
- Configure the main window.
- Initialize required services.
- Connect application components.
- Start the main event loop.
- Coordinate initial screen loading.

Must not contain hotel business logic.

### gui/

Contains graphical user interface components.

Responsibilities:

- Display application data.
- Collect user input.
- Handle user interaction.
- Navigate between screens.
- Invoke service methods.
- Display operation results and validation feedback.

Must not:

- Implement core reservation algorithms.
- Directly manipulate persistent storage.
- Duplicate existing service functionality.
- Contain unrelated business rules.

### gui/app.py

Navigation of the desktop window. `App` holds the window (`root`), the
`HotelSystem` facade (`app.hotel`), the shown page, its name, the Jarvis
overlay and the admin login flag (`is_admin`). Jarvis only reads the flag; after a
voice login it returns the action `admin_login`, and the overlay sets the flag. `App.show(name)` switches pages (`PAGES`), `App.refresh_current_page()`
rebuilds the page after a language/currency change.

Pages are created as `Page(root, app)`: they navigate with `self.app.show(...)`
and get data through `self.hotel = app.hotel`. Admin sections and dialogs
receive only the facade.

### gui/theme.py

Single source of truth for visual tokens.

### gui/widgets.py

Contains reusable visual components.

Widgets must not depend on hotel business logic.

### services/

Contains application business logic.

Responsibilities may include:

- Reservation management
- Room availability
- Customer management

Services must not depend on GUI components.

### services/hotel_system.py

`HotelSystem` is a Facade: the single entry point of the service layer for
the FastAPI server, the desktop GUI and Jarvis. It contains no business rules;
each method passes the call to the responsible service. It keeps no client
state and must not import `gui/`.

The services behind it (one responsibility each):

| Module | Class / functions | Responsibility |
|---|---|---|
| `initialization.py` | `create_services()` | Creates `Storage` and all services and connects them |
| `room_manager.py` | `RoomManager` | Rooms (CRUD) and branches |
| `reservation_manager.py` | `ReservationManager` | Loading, search, create/update/cancel, check-in/out |
| `availability.py` | `AvailabilityService`, `is_room_free()` | Free/busy rooms, daily status, occupancy calendar |
| `guest_manager.py` | `GuestManager` | Guest history (CRM) built from reservations |
| `pricing.py` | functions | Seasonal/weekend stay price |
| `analytics.py` | `AnalyticsService`, `calculate_analytics()` | Occupancy, dashboard statistics, analytics report |
| `reviews.py` | `ReviewService` | Guest reviews and average rating |
| `support.py` | `SupportService` | Support tickets |
| `authentication.py` | `check_login()` | Admin credentials |
| `validators.py` | functions | Guest name/email/phone checks, date parsing |
| `storage.py` | `Storage` | Reading and writing the JSON files |

A service receives only the services it needs in its constructor.
`ReservationManager` uses the plain function `is_room_free()` instead of
`AvailabilityService`, because `AvailabilityService` itself loads reservations
through `ReservationManager` (this avoids a circular dependency).

New functionality goes into the responsible service; add a delegating method
to `HotelSystem` only when the API, GUI or Jarvis needs it.

### models/

Contains domain entities where appropriate.

Models should represent application data and relevant
domain behavior without depending on the GUI.

Do not create duplicate models if equivalent classes
already exist elsewhere in the repository.

### data/

Contains local application data when required.

Use the existing storage format and conventions.
Do not change the persistence mechanism without approval.

Branches (hotels in different countries) live in `branches.json`
(city, contacts, currency and exchange rate, map coordinates).
All branches share the rooms from `rooms.json`; every reservation stores
its `branch`, so availability is counted per branch. Prices are stored
in USD and converted with `Branch.format_price()` only for display.
Reservations without a branch belong to the default branch (`russia`).

### img/

Contains application images and other visual assets.

### api/

FastAPI server that connects the Vue mobile app (`mobile/`) to `services/`.

- `api/main.py` — endpoints. Each one converts HTTP input into arguments
  of a `HotelSystem` method and its result into JSON. It must not contain
  business rules; service `ValueError`s become HTTP 400 with their message.
- `api/schemas.py` — Pydantic request bodies and functions that turn model
  objects into JSON dicts (the models themselves stay unchanged).
- Admin endpoints (`/admin/...`) use HTTP Basic with the desktop admin login
  (`HotelSystem.check_login`).
- Language and currency: the app sends `X-Lang` / `X-Currency` (plain links such as the
  PDF receipt use `?lang=&currency=`); a middleware sets them in `services/i18n.py` for each
  request, so service messages, pricing tags and receipts match the app. `i18n.py` keeps
  them as module state, which is fine for a demo with one client.
- Endpoints for the customer page besides rooms and reservations: `/i18n/{lang}` (texts and
  currencies of `services/i18n.py`), `/rooms/types` with the price `quote` of
  `calculate_stay_price`, `/phone-countries` and `/guests/check` (booking dialog),
  `payment_method` + `card` in `POST /reservations` (checked by `services/payment.py`,
  never stored), `/reservations/{id}/qr.png` and `/receipt.pdf` (`services/receipt.py`),
  `/reviews`, `/support-tickets`, `/map-tiles/{layer}/{z}/{x}/{y}.png` (the tile cache of
  `services/gmaps.py`).

`services/payment.py` holds the demo card rules, shared by `gui/payment.py` and the API
(the API must not import `gui/`).

The API and the desktop app share only the JSON files. The open admin panel
checks `HotelSystem.data_version()` (file modification times) every 2 seconds
and calls `refresh()` of the shown section when it changed.

On the Vue side `mobile/src/api.js` is the only place that knows the URLs:
one function per endpoint. Run with `uvicorn api.main:app --reload --host 0.0.0.0`.

### mobile/ (Vue + Capacitor)

The same Vue page runs in a browser and, wrapped by Capacitor, as an Android
app (`mobile/android/`, generated by `npx cap add android`; edit the Vue code,
not the copied files in `android/app/src/main/assets/public`).

- `capacitor.config.json` — app id `com.lofthouse.app`. `androidScheme: "http"`
  and `cleartext: true` let the app call the local API over plain HTTP
  (an `https` page may not call `http`, and Android blocks HTTP by default).
  Suitable for the demo in a local network only.
- `.env.app` — API address for the app build (`npm run build:app`), because
  inside the app the page cannot guess the computer's address.
- iOS is not added: it needs macOS with Xcode (`npx cap add ios`).

Inside `mobile/src`:

- `api.js` — HTTP calls, one function per endpoint.
- `store.js` — shared reactive state (chosen hotel, search fields, rooms,
  lookup results) and the actions components call. The only file that
  uses `api.js`; it follows the steps of `gui/customer.py`.
- `i18n.js` — chosen language and currency (saved on the phone) and the functions of
  `services/i18n.py` in JS (`t`, `tf`, `translate`, `formatPrice`, ...); the words themselves
  come from the API, only the splash texts live here (they are needed before the server answers).
- `content.js` — sample stories, navigation, photos and date helpers.
- `components/` — sections of the page and the dialogs; they read the store
  and call its actions, they never call the API themselves.
- `logo.js` + `SplashScreen.vue` — brand book wordmark split into letters and
  the animated splash (Motion for Vue, `motion-v`: the Vue version of
  Framer Motion, which itself is React-only). The splash stays until the
  first data is loaded and offers "Try Again" when the API is unreachable.

Validation messages come from the Python services; the forms use
`novalidate`, so the browser does not show its own messages instead.

## 6. Application Flow

Typical interaction:

1. The user interacts with a GUI component.
2. The GUI collects the required input.
3. The GUI calls an appropriate service method.
4. The service validates the operation.
5. The service executes the business logic.
6. The service returns a result.
7. The GUI updates the interface.

Business rules must remain in the service or domain layer.

## 7. Architecture Changes

Before making structural changes:

1. Inspect the existing implementation.
2. Identify the affected modules.
3. Determine whether existing components can be reused.
4. Evaluate compatibility with other screens.
5. Explain significant changes before implementing them.

Prefer small, understandable changes over large rewrites.

## 8. Source of Truth

The actual repository is the source of truth for the
current implementation.

This document defines architectural intent.

If the implementation conflicts with this document,
report the discrepancy instead of silently rewriting
unrelated application code.
