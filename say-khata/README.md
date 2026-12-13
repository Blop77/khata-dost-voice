# Say Khata (dark front end)

A static page for Khata Dost: one glowing triangle on a black stage. Say "Khata" (or tap the triangle) and speak the entry; the glow and bars follow your voice and the reply. Tap anywhere else to open the khata.

- Calls the Khata Dost API at `https://khata-dost.onrender.com` (CORS is open). Use `?api=http://localhost:8000` to point it at a local server.
- No build step. Deployed on Vercel with this folder as the root directory.
- The "Khata" wake word uses the browser's speech recognition (Chrome). Where it isn't available, tap the triangle.
