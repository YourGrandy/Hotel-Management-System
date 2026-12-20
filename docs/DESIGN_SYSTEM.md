# LoftHouse — Design System

## 1. Color Palette

| Token      | HEX     | Usage                    |
| ---------- | ------- | ------------------------ |
| BG         | #252B33 | Main background          |
| GOLD       | #D4C07F | Primary actions, accents |
| GOLD_HOVER | #BFAA66 | Primary button hover     |
| BRONZE     | #5B3D24 | Analytics chart gradient |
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
- Numbers (prices, codes): Arial bold; Georgia has old-style digits that look uneven.

Type scale (theme.py): `TEXT_SMALL` 11, `TEXT_BODY` 13, `TEXT_LEAD` 15,
`TEXT_TITLE` 19, `TEXT_SECTION` 30, `TEXT_HERO` 42.

CustomTkinter multiplies font sizes by the screen scaling, plain tk
(canvas text, ttk widgets such as DateEntry) does not. For those, pass the
size through `pixel_size()` in customer.py so the same token looks the same size.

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

### Customer Page Layout

The customer page is one scrolling landing page
(layout inspired by the WDM&Co hotel template, colors from theme.py):

1. Navigation bar: logo, links Home / Rooms / Destinations / Reviews & Support /
   My Reservation (the link of the section on the screen is gold on FIELD), TR / EN and
   currency (TRY / EUR / RUB / BAM) selectors, Admin button (desktop only).
2. Hero: photo of the chosen hotel with a dark gradient, rounded corners and a frosted
   booking bar (location, check-in, check-out, guests, round search button)
   hanging over its bottom edge. Drawn with Pillow on a canvas.
3. Rooms: centered header, Available / All Rooms filter,
   one card per room type (photo, average price per night with the weekend / season
   tags of services/pricing.py, free rooms left, total for the stay, Reserve button);
   up to 4 columns, 4 cards on 3 columns are shown as 2 + 2.
4. Destinations: Google Maps view (services/gmaps.py tiles: Map / Satellite / Hybrid,
   zoom, Focus on Branch, World, drag, double click) with gold pins, one pill button per
   hotel, the hotel's contact line, View Rooms / Open in Google Maps / Get Directions.
5. Reviews & Support: guest average, story cards (the newest saved reviews first,
   initials avatar, numeric rating out of five, quote in Georgia italic), Rate Your Stay and 24/7 Support forms.
6. My Reservation: rounded panel with the lookup field, result cards below
   (border and badge in the status color, PDF / QR receipt, Edit / Cancel for active ones).
7. Footer: about, links, contact of the chosen hotel, copyright line.

The mouse wheel and touchpad scroll the page smoothly: the page eases to the scrolled
position in about 0.2 s instead of jumping. Navigation links jump to their section at once.

Booking takes two steps. Guests enter their details, then choose card payment or
payment at the hotel. The PDF / QR receipt follows. Phone numbers use the selected
country's digit groups and maximum length from services/phone.py. Card numbers
display four groups of four digits. The security code accepts three or four digits.

The mobile app (`mobile/`) has the same sections, texts and flow in one column,
without Jarvis and without the Admin button. Its choice of language and currency is kept
on the phone; the desktop default is Turkish with TRY.

Content is centered with a maximum width of 1140 px.

Hotels (branches) are described in data/branches.json. Choosing a hotel
(location menu, map pin or pill) changes the hero photo, room photos
(assets/branches/<id>/, falling back to assets/rooms/), currency and contacts.

### Mobile App Icon and Splash

- App icon: the monogram "LH" — the L and H of the brand book wordmark
  (presentation/presentations/design/brand-book-a4.html) placed side by side,
  GOLD on BG. Android uses a vector adaptive icon (also the themed icon).
- Launch screen: BG with the same monogram (Android 12+ system splash and
  `drawable/splash.xml` for older versions).
- Animated splash (`mobile/src/components/SplashScreen.vue`): starts with
  the monogram at the launch icon's size, L and H slide apart into the
  "LoftHouse" wordmark, the other letters fade in, then a gold line and the
  letter-spaced tagline "BOUTIQUE HOTELS". About 2 s; only fades with the
  system "reduce motion" setting.
- Error text on dark backgrounds uses `--red-text` (a lighter RED):
  RED itself is too dark for small text.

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
