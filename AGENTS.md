# AGENTS.md — LoftHouse

## 1. Required Documentation

Before working on the project:

- Read docs/ARCHITECTURE.md for architectural decisions.
- Read docs/DESIGN_SYSTEM.md for GUI-related tasks.
- Read README.md when setup or execution is relevant.

Inspect the actual implementation before making changes.

Do not assume that documented or planned features
have already been implemented.

## 2. General Development Rules

- Make the smallest reasonable change required.
- Preserve existing functionality.
- Follow existing project conventions.
- Reuse existing classes, functions and components.
- Do not duplicate functionality.
- Do not introduce unnecessary abstractions.
- Do not introduce new dependencies without approval.
- Do not modify unrelated files.
- Do not implement unrequested features.
- Do not perform large refactoring without approval.

## 3. Code Style

- Follow PEP 8 and existing project conventions.
- Use snake_case for functions and variables.
- Use PascalCase for classes.
- Use UPPER_CASE for constants.
- Use descriptive English names.
- Prefer readable code over clever code.
- Keep functions focused on a single responsibility.
- Use comments to explain non-obvious decisions.
- Avoid comments that merely repeat the code.
- Use type hints when they improve clarity.

## 4. Educational Requirements

This is a university project, not a production-scale
enterprise application.

- Prefer straightforward solutions.
- Avoid unnecessary design patterns.

## 5. Working Procedure

Before implementation:

1. Understand the requested task.
2. Inspect relevant source files.
3. Identify existing reusable components.
4. Check relevant documentation.
5. Identify dependencies and potential side effects.

During implementation:

1. Modify only relevant files.
2. Follow the existing architecture from docs/ARCHITECTURE.md.
3. Preserve compatibility with other components.
4. Handle relevant edge cases.
5. Avoid unrelated improvements.

After implementation:

1. Review the changes.
2. Check imports and method signatures.
3. Verify affected functionality when possible.
4. Report changes and any unresolved issues.

## 13. Communication

When completing a task, report:

- What was changed.
- Which files were modified.
- Why significant decisions were made.
- How the changes were verified.
- Any remaining issues or assumptions.

Keep explanations concise and technically accurate.

When explaining code, prioritize understanding over
unnecessary complexity.

## 14. Documentation Maintenance

Update documentation when relevant architectural or
design decisions change. If you do it report what you changed and why.

## 15. Prohibited Actions

Without explicit approval, do not:

- Rewrite the entire project.
- Change the technology stack.
- Introduce a database.
- Install additional dependencies.
- Delete existing application features.
- Rename major project directories.
- Modify unrelated modules.
- Commit or push changes.
