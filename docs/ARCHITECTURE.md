# LoftHouse — Project Architecture

## 1. Project Overview

LoftHouse is a desktop hotel reservation management system.

The application provides two main interfaces:

- Customer Panel
- Admin Panel
  and a welcome page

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
│ ├── hotel_system.py
│ └── ...
├── models/
│ └── ...
├── data/
│ └── ...
├── img/
├── tests/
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

Central hotel-related service module.

Inspect its existing classes and methods before extending it.

Do not duplicate existing functionality or invent methods
that have not been implemented.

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
