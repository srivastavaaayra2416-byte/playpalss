import os, uuid
from datetime import datetime, timezone
from flask import Flask, jsonify, request, send_from_directory
from flask_socketio import SocketIO, join_room, leave_room, emit
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-before-deployment")
db_url = os.getenv("DATABASE_URL", "sqlite:///playpals_dev.db")
for prefix in ("postgres://", "postgresql://"):
    if db_url.startswith(prefix):
        db_url = "postgresql+psycopg://" + db_url[len(prefix):]
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)
CORS(app, origins=os.getenv("CORS_ORIGINS", "*").split(","))
socketio = SocketIO(app, cors_allowed_origins="*" if os.getenv("CORS_ORIGINS", "*") == "*" else os.getenv("CORS_ORIGINS").split(","))

def uid():
    return str(uuid.uuid4())

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.String(36), primary_key=True, default=uid)
    guest_key = db.Column(db.String(80), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    profile = db.relationship("PlayerProfile", backref="user", uselist=False, cascade="all,delete-orphan")
    stats = db.relationship("PlayerStatistics", backref="user", uselist=False, cascade="all,delete-orphan")

class PlayerProfile(db.Model):
    __tablename__ = "player_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id"), unique=True, nullable=False)
    display_name = db.Column(db.String(30), nullable=False, default="Player One")
    avatar = db.Column(db.String(12), default="👾")
    bio = db.Column(db.String(160), default="")

class PlayerStatistics(db.Model):
    __tablename__ = "player_statistics"
    user_id = db.Column(db.String(36), db.ForeignKey("users.id"), primary_key=True)
    games_played = db.Column(db.Integer, default=0)
    wins = db.Column(db.Integer, default=0)
    losses = db.Column(db.Integer, default=0)
    total_score = db.Column(db.BigInteger, default=0)

class Room(db.Model):
    __tablename__ = "rooms"
    id = db.Column(db.String(36), primary_key=True, default=uid)
    room_code = db.Column(db.String(8), unique=True, nullable=False, index=True)
    host_user_id = db.Column(db.String(36), db.ForeignKey("users.id"))
    status = db.Column(db.String(20), default="waiting")
    max_players = db.Column(db.Integer, nullable=False, default=8)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class RoomPlayer(db.Model):
    __tablename__ = "room_players"
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.String(36), db.ForeignKey("rooms.id"), nullable=False)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    display_name = db.Column(db.String(30), nullable=False)
    joined_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    __table_args__ = (db.UniqueConstraint("room_id", "user_id"),)

class MatchHistory(db.Model):
    __tablename__ = "game_history"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False, index=True)
    game_type = db.Column(db.String(40), nullable=False)
    result = db.Column(db.String(20), nullable=False)
    score = db.Column(db.Integer, default=0)
    completed_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class Friend(db.Model):
    __tablename__ = "favourite_players"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False)
    friend_name = db.Column(db.String(30), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    __table_args__ = (db.UniqueConstraint("user_id", "friend_name"),)

def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}

def number(value, default=0):
    try:
        return max(0, min(int(value), 2_000_000_000))
    except (TypeError, ValueError, OverflowError):
        return default

def parse_date(value):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            pass
    return datetime.now(timezone.utc)

def room_names(room):
    rows = RoomPlayer.query.filter_by(room_id=room.id).order_by(RoomPlayer.id).all()
    return [p.display_name for p in rows]

def get_user(guest_key, create=True):
    if not isinstance(guest_key, str) or not 0 < len(guest_key) <= 80:
        return None
    user = User.query.filter_by(guest_key=guest_key).first()
    if not user and create:
        user = User(guest_key=guest_key)
        db.session.add(user)
        db.session.flush()
        db.session.add(PlayerProfile(user_id=user.id))
        db.session.add(PlayerStatistics(user_id=user.id))
        db.session.commit()
    return user

@app.get("/")
def home():
    return send_from_directory(os.path.join(os.path.dirname(__file__), "..", "frontend"), "index.html")

@app.get("/api/health")
def health():
    return jsonify(status="ok", database=app.config["SQLALCHEMY_DATABASE_URI"].split(":")[0])

@app.post("/api/player/sync")
def sync_player():
    data = body()
    user = get_user(data.get("guest_key"))
    if not user:
        return jsonify(error="guest_key is required"), 400
    profile = user.profile or PlayerProfile(user_id=user.id)
    profile.display_name = str(data.get("name", profile.display_name))[:30] or "Player One"
    profile.avatar = str(data.get("avatar", profile.avatar))[:12]
    profile.bio = str(data.get("bio", profile.bio or ""))[:160]
    stats = user.stats or PlayerStatistics(user_id=user.id)
    stats.games_played = number(data.get("played"), stats.games_played or 0)
    stats.wins = number(data.get("wins"), stats.wins or 0)
    stats.losses = number(data.get("losses"), stats.losses or 0)
    stats.total_score = number(data.get("points"), stats.total_score or 0)
    db.session.add_all([profile, stats])
    if isinstance(data.get("friends"), list):
        Friend.query.filter_by(user_id=user.id).delete()
        names = [str(n).strip()[:30] for n in data["friends"]]
        for n in dict.fromkeys(filter(None, names)):
            db.session.add(Friend(user_id=user.id, friend_name=n))
    if isinstance(data.get("history"), list):
        MatchHistory.query.filter_by(user_id=user.id).delete()
        # the page lists newest first, so insert oldest first
        for h in reversed(data["history"][:200]):
            if isinstance(h, dict):
                db.session.add(MatchHistory(user_id=user.id, game_type=str(h.get("game", "Game"))[:40],
                    result=str(h.get("result", "Completed"))[:20], score=number(h.get("score")),
                    completed_at=parse_date(h.get("date"))))
    db.session.commit()
    return jsonify(user_id=user.id, name=profile.display_name, avatar=profile.avatar, games_played=stats.games_played)

@app.get("/api/player/<guest_key>")
def player_data(guest_key):
    user = get_user(guest_key, create=False)
    if not user:
        return jsonify(error="Player not found"), 404
    return jsonify(
        guest_key=guest_key,
        name=user.profile.display_name if user.profile else "Player One",
        avatar=user.profile.avatar if user.profile else "👾",
        bio=user.profile.bio if user.profile else "",
        played=user.stats.games_played if user.stats else 0,
        wins=user.stats.wins if user.stats else 0,
        losses=user.stats.losses if user.stats else 0,
        points=user.stats.total_score if user.stats else 0,
        friends=[f.friend_name for f in Friend.query.filter_by(user_id=user.id).all()],
        history=[{"game":h.game_type,"result":h.result,"score":h.score,
                  "date":h.completed_at.date().isoformat()} for h in
                 MatchHistory.query.filter_by(user_id=user.id).order_by(MatchHistory.completed_at.desc(), MatchHistory.id.desc()).all()]
    )

@app.post("/api/player/<guest_key>/friends")
def add_friend(guest_key):
    user = get_user(guest_key, create=False)
    name = str((body()).get("name", "")).strip()[:30]
    if not user or not name:
        return jsonify(error="Player and friend name are required"), 400
    if not Friend.query.filter_by(user_id=user.id, friend_name=name).first():
        db.session.add(Friend(user_id=user.id, friend_name=name))
        db.session.commit()
    return jsonify(friends=[f.friend_name for f in Friend.query.filter_by(user_id=user.id).all()])

@app.post("/api/player/<guest_key>/matches")
def add_match(guest_key):
    user = get_user(guest_key, create=False)
    data = body()
    if not user:
        return jsonify(error="Player not found"), 404
    match = MatchHistory(user_id=user.id, game_type=str(data.get("game","Game"))[:40],
                         result=str(data.get("result","Completed"))[:20], score=number(data.get("score")))
    db.session.add(match)
    db.session.commit()
    return jsonify(saved=True, match_id=match.id), 201

@app.post("/api/rooms")
def create_room():
    data = body()
    guest_key = data.get("guest_key")
    user = get_user(guest_key)
    if not user:
        return jsonify(error="guest_key is required"), 400
    code = str(uuid.uuid4()).replace("-", "")[:6].upper()
    while Room.query.filter_by(room_code=code).first():
        code = str(uuid.uuid4()).replace("-", "")[:6].upper()
    room = Room(room_code=code, host_user_id=user.id,
                max_players=max(2, min(10, number(data.get("max_players"), 8))))
    db.session.add(room)
    db.session.flush()
    db.session.add(RoomPlayer(room_id=room.id, user_id=user.id,
                              display_name=user.profile.display_name))
    db.session.commit()
    return jsonify(room_code=code, status=room.status, max_players=room.max_players, players=[user.profile.display_name]), 201

@app.post("/api/rooms/<code>/join")
def join_room_api(code):
    data = body()
    user = get_user(data.get("guest_key"))
    if not user:
        return jsonify(error="guest_key is required"), 400
    room = Room.query.filter_by(room_code=code.upper(), status="waiting").first()
    if not room:
        return jsonify(error="Room not found or no longer accepting players"), 404
    existing = RoomPlayer.query.filter_by(room_id=room.id, user_id=user.id).first()
    count = RoomPlayer.query.filter_by(room_id=room.id).count()
    if not existing and count >= room.max_players:
        return jsonify(error="Room is full"), 409
    if not existing:
        db.session.add(RoomPlayer(room_id=room.id, user_id=user.id,
                                  display_name=user.profile.display_name))
        db.session.commit()
    players = [p.display_name for p in RoomPlayer.query.filter_by(room_id=room.id).all()]
    return jsonify(room_code=room.room_code, players=players, max_players=room.max_players)

@app.get("/api/rooms/<code>")
def room_details(code):
    room = Room.query.filter_by(room_code=code.upper()).first_or_404()
    players = [p.display_name for p in RoomPlayer.query.filter_by(room_id=room.id).all()]
    return jsonify(room_code=room.room_code, status=room.status, players=players, max_players=room.max_players)

# live connections: socket id -> (room code, user id). Works with one server process.
connections = {}

@socketio.on("room:join")
def socket_room_join(data):
    data = data if isinstance(data, dict) else {}
    code = str(data.get("room_code", "")).upper()
    user = get_user(data.get("guest_key"), create=False)
    room = Room.query.filter_by(room_code=code).first()
    if not user or not room:
        return
    if not RoomPlayer.query.filter_by(room_id=room.id, user_id=user.id).first():
        # reconnecting after a refresh or network drop
        if RoomPlayer.query.filter_by(room_id=room.id).count() >= room.max_players:
            return
        db.session.add(RoomPlayer(room_id=room.id, user_id=user.id,
                                  display_name=user.profile.display_name))
        db.session.commit()
    connections[request.sid] = (code, user.id)
    join_room(code)
    emit("room:players", {"room_code": code, "players": room_names(room)}, to=code)

def remove_connection(sid):
    entry = connections.pop(sid, None)
    if not entry or entry in connections.values():  # still open in another tab
        return
    code, user_id = entry
    room = Room.query.filter_by(room_code=code).first()
    if room:
        RoomPlayer.query.filter_by(room_id=room.id, user_id=user_id).delete()
        db.session.commit()
        socketio.emit("room:players", {"room_code": code, "players": room_names(room)}, to=code)

@socketio.on("room:leave")
def socket_room_leave(data=None):
    entry = connections.get(request.sid)
    if entry:
        leave_room(entry[0])
        remove_connection(request.sid)

@socketio.on("disconnect")
def socket_disconnect(reason=None):
    remove_connection(request.sid)

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=False, allow_unsafe_werkzeug=True)
