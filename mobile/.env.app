# Used only by `npm run build:app` (the Capacitor app). Inside the app the page runs on the
# phone itself, so api.js cannot guess the computer's address and needs it here.
# Android emulator: 10.0.2.2 is the emulator's name for the computer it runs on.
# Real phone: the computer's IPv4 address in the same Wi-Fi (`ipconfig`), e.g. http://192.168.1.20:8000
VITE_API_URL=http://100.107.97.48:8000
