## Quick start
`pip install -r requirements.txt`, then `python backend/app.py`, then open http://127.0.0.1:5000. Keep that terminal open.

# PLAYPALS — Database-connected starter

## What is connected
- PostgreSQL-compatible Flask/SQLAlchemy backend (SQLite fallback for local quick-start).
- Player identity keyed by a browser guest key.
- Profile and statistics sync API.
- Friends/favourites persistence API.
- Match-history persistence API.
- Database-backed room creation and joining.
- Socket.IO room presence events.
- Frontend attempts API sync and retains browser-local fallback when the API is offline.

## Run locally with SQLite first
1. Install Python 3.10+.
2. In the project folder: `python -m venv .venv`
3. Activate it, then run: `pip install -r requirements.txt`
4. Start backend: `python backend/app.py` (creates `instance/playpals_dev.db` automatically).
5. In another terminal: `cd frontend && python -m http.server 8000`
6. Open `http://127.0.0.1:8000`.

## Use PostgreSQL
1. Install and start PostgreSQL.
2. Create a database named `playpals`.
3. Copy `.env.example` to `.env`, set `DATABASE_URL` and a strong `SECRET_KEY`.
4. Export the environment variables (or load `.env` with your preferred process manager).
5. Run `python backend/app.py`.
The app creates its starter tables on first run. `schema.sql` contains the broader PRD schema for the remaining production entities.

## Frontend API setting
The frontend defaults to `http://127.0.0.1:5000`. To change it, run in the browser console:
`localStorage.setItem('playpals_api','https://YOUR_API_HOST')` then refresh.

## API endpoints
- `GET /api/health`
- `POST /api/player/sync`
- `GET /api/player/<guest_key>`
- `POST /api/player/<guest_key>/friends`
- `POST /api/player/<guest_key>/matches`
- `POST /api/rooms`
- `GET /api/rooms/<code>`
- `POST /api/rooms/<code>/join`

## Production work still required
This is a database-connected MVP foundation, not a finished public multiplayer launch. Add registered accounts and secure authentication, migrations (Alembic), server-authoritative game rounds/scoring, private Secret Agent role delivery and Duo Trouble clues, complete friends identity relationships, rate limits, input validation, CSRF/auth protections as appropriate, reconnection recovery, automated tests, HTTPS, backups and deployment. Guest identity is browser-specific until linked to a registered account. The game demos currently run in the browser; their results should be submitted to the match API from a trusted server-side game flow before being treated as competitive official results.


## Online room-code update
- Players create a room or join with its six-character code from their own device.
- The lobby displays connected room members and refreshes its roster through Socket.IO.
- The pass-the-device Secret Agent demo has been removed. Starting a game requires a room with at least two players.
- This update provides online room creation/joining and live lobby presence. Real-time synchronized gameplay, private Secret Agent role delivery, voting, and shared Word Chaos/Duo Trouble state are still future server-side work; the interface does not claim those are complete.
