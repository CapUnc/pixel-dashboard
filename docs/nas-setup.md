# Moving the display to the Synology NAS

The display runs as one Docker container in Container Manager. The Mac simulator is only for building; on the
NAS it talks to the real Pixoo.

## Before you start

- [ ] **Container Manager**: Package Center → install Container Manager (check your model supports it).
- [ ] **Clock**: Control Panel → Regional Options → Time → sync with an NTP server. All timing (New Year's Eve, game
  clocks) uses the NAS clock.
- [ ] **Pixoo address**: in your router, reserve a fixed IP for the Pixoo so the NAS always finds it.

## Install

1. Copy the project folder to the NAS, e.g. `/volume1/docker/pixel-display`. Leave out `.venv`, `pictures` and
   `.env` (they aren't needed there). Copy `data/settings.json`, `data/household.json`, `assets/approved` and
   `assets/manifest.json` if you want your current settings and art.
2. Make a photos folder on the NAS, e.g. `/volume1/photo/PixelDisplay`, and put photos in it. Close-ups work
   best. If you use a different folder, change the last line of `compose.yaml`.
3. In the project folder, create a file named `.env` with your values (never paste these in chat):
   ```
   PIXOO_IP=192.168.1.50
   GEMINI_API_KEY=...
   ICLOUD_USER=...
   ICLOUD_APP_PASSWORD=...
   SHORTCUT_TOKEN=...
   SPOTIFY_CLIENT_ID=...
   SPOTIFY_CLIENT_SECRET=...
   ```
4. Container Manager → **Project** → **Create** → name it `pixel-display`, path = the project folder, source =
   "Use existing docker-compose.yml". It builds the image and starts the container.
5. Open `http://<nas address>:8064` on your phone. The live view should match the Pixoo.
6. **Spotify:** its sign-in only works from a browser on the machine running the display, so sign in once on the
   Mac (Console → Settings → Spotify → Connect), then copy `data/spotify.json` from the Mac to the NAS's `data/`
   folder and restart the container.
7. **Turn off the Mac's copy** so two displays don't fight over the Pixoo:
   `launchctl bootout gui/$(id -u)/local.pixel-dashboard` on the Mac (and delete
   `~/Library/LaunchAgents/local.pixel-dashboard.plist` so it doesn't come back at login).

## After

- Logs: `data/logs/pixel.log` in the project folder (rotated automatically).
- Back up `data/` and `assets/approved` with Hyper Backup.
- To update: copy the new code over, then Container Manager → Project → pixel-display → **Build** (or Stop, then
  Build, then Start).
- Point the grocery Shortcut at `http://<nas address>:8064/api/grocery`.
- Then play a few alerts from the console (Settings → Test mode) and watch the board; the device's measured behaviour is in `docs/device-notes.md`.

## Networking

The container uses host networking (`network_mode: host` in `compose.yaml`). Alert GIFs are played by telling the
Pixoo a web address on the display's console to fetch them from, and with Docker's default network the display
would only know its private container address, which the Pixoo can't reach. If the auto-detected address is ever
wrong (several network cards), set `CONSOLE_HOST=<nas address>` in `.env`.

## Not yet verified

The image hasn't been built yet: there's no Docker on the Mac it was written on (checked 2026-11-02). If the
first build fails, the log in Container Manager says why; the likely spots are the Tk library the pixoo package
imports, and OpenCV's system libraries. The quickest check is to build it once, on the NAS or with Docker Desktop
on the Mac, before the move.
