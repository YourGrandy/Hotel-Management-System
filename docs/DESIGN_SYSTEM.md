# LoftHouse — Design System

## 1. Color Palette

| Token      | HEX     | Usage                    |
| ---------- | ------- | ------------------------ |
| BG         | #252B33 | Main background          |
| GOLD       | #D4C07F | Primary actions, accents |
| GOLD_HOVER | #BFAA66 | Primary button hover     |
| WHITE      | #FFFFFF | Primary text             |
| FIELD      | #4E535C | Input field background   |

Additional colors such as PANEL, MUTED and RED must
follow their existing definitions in theme.py.

### Color Rules

- Use theme.py as the single source of truth for colors.
- Never hardcode colors in individual GUI screens.
- Use gold for important actions and visual accents.
- Maintain sufficient contrast between text and background.
- Avoid introducing new colors without justification.

## 2. Typography

- Headings: Georgia
- Body: Arial

## 3. Buttons

### Button Rules

- Reuse existing button components from widgets.py.
- Maintain consistent button heights and corner radius.
- Provide clear hover feedback.
- Use descriptive action labels.
- Avoid excessive animation.
- Prevent visible background artifacts around rounded corners.

## 4. Input Fields

- Use consistent field heights and corner radii.
- Provide descriptive labels.
- Use placeholder text only as supplementary guidance.
- Display validation errors clearly.
- Mask password fields.
- Maintain consistent spacing between fields.

## 5. Reusable Components

Reusable interface components should be defined in widgets.py.

Examples:

- Buttons
- Labels
- Entries
- text for putting for create_text on canvas

Do not duplicate existing components across screens.

Extract new components only when they are genuinely reusable.

## 6. Screen Consistency

All screens must follow the same:

- Color palette
- Typography
- Spacing system
- Button styles
- Input styles
- Navigation conventions
- Error and feedback patterns

Customer and admin panels may have different layouts,
but must retain the same visual identity.

## 7. Images and Assets

- Keep images in the project's existing asset directory.
- Use pathlib for resolving asset paths.
- Preserve image aspect ratios.
- Use Pillow for image processing when necessary.
- Avoid stretching or distorting images.
- Keep image references alive when required by Tkinter.
- Do not duplicate image assets unnecessarily.

## 12. Implementation Rules

- theme.py defines visual tokens.
- widgets.py defines reusable interface components.
- Individual screens define layout and screen-specific behavior.
- Business logic must not be implemented inside visual components.
- Inspect existing components before creating new ones.
- Existing approved designs take priority over suggested defaults.
