CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE TABLE users (
 user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), email VARCHAR(255) UNIQUE,
 password_hash TEXT, account_type VARCHAR(20) NOT NULL DEFAULT 'guest',
 created_at TIMESTAMPTZ DEFAULT now(), last_active TIMESTAMPTZ, is_active BOOLEAN DEFAULT true
);
CREATE TABLE player_profiles (
 profile_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
 display_name VARCHAR(30) NOT NULL, avatar_url TEXT, bio VARCHAR(160), updated_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE rooms (
 room_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), room_code VARCHAR(8) UNIQUE NOT NULL,
 host_user_id UUID REFERENCES users(user_id), status VARCHAR(20) DEFAULT 'waiting',
 max_players INT NOT NULL DEFAULT 8, created_at TIMESTAMPTZ DEFAULT now(), expires_at TIMESTAMPTZ
);
CREATE TABLE room_players (
 room_player_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), room_id UUID REFERENCES rooms(room_id) ON DELETE CASCADE,
 user_id UUID REFERENCES users(user_id), joined_at TIMESTAMPTZ DEFAULT now(), left_at TIMESTAMPTZ,
 is_host BOOLEAN DEFAULT false, connection_status VARCHAR(20) DEFAULT 'connected', UNIQUE(room_id,user_id)
);
CREATE TABLE games (
 game_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), room_id UUID REFERENCES rooms(room_id),
 game_type VARCHAR(30) NOT NULL, status VARCHAR(20) DEFAULT 'active', started_at TIMESTAMPTZ DEFAULT now(),
 ended_at TIMESTAMPTZ, winner_user_id UUID REFERENCES users(user_id)
);
CREATE TABLE game_rounds (
 round_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), game_id UUID REFERENCES games(game_id) ON DELETE CASCADE,
 round_number INT NOT NULL, round_type VARCHAR(40), round_data JSONB DEFAULT '{}',
 started_at TIMESTAMPTZ, ended_at TIMESTAMPTZ, UNIQUE(game_id,round_number)
);
CREATE TABLE player_answers (
 answer_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), round_id UUID REFERENCES game_rounds(round_id),
 user_id UUID REFERENCES users(user_id), answer_text TEXT, is_correct BOOLEAN,
 response_time_ms INT, submitted_at TIMESTAMPTZ DEFAULT now(), UNIQUE(round_id,user_id)
);
CREATE TABLE scores (
 score_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), game_id UUID REFERENCES games(game_id),
 user_id UUID REFERENCES users(user_id), round_id UUID REFERENCES game_rounds(round_id),
 points INT NOT NULL, reason VARCHAR(100), created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE secret_words (
 word_pair_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), category VARCHAR(60),
 majority_word VARCHAR(100), imposter_word VARCHAR(100), difficulty VARCHAR(20), is_active BOOLEAN DEFAULT true
);
CREATE TABLE secret_roles (
 role_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), game_id UUID REFERENCES games(game_id),
 user_id UUID REFERENCES users(user_id), role VARCHAR(20), assigned_word VARCHAR(100), UNIQUE(game_id,user_id)
);
CREATE TABLE votes (
 vote_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), game_id UUID REFERENCES games(game_id),
 voter_id UUID REFERENCES users(user_id), target_id UUID REFERENCES users(user_id),
 created_at TIMESTAMPTZ DEFAULT now(), UNIQUE(game_id,voter_id)
);
CREATE TABLE duo_missions (
 mission_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), mission_name VARCHAR(80), description TEXT,
 difficulty VARCHAR(20), mission_config JSONB DEFAULT '{}', is_active BOOLEAN DEFAULT true
);
CREATE TABLE duo_clues (
 clue_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), game_id UUID REFERENCES games(game_id),
 mission_id UUID REFERENCES duo_missions(mission_id), user_id UUID REFERENCES users(user_id), clue_content TEXT
);
CREATE TABLE player_connections (
 connection_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users(user_id),
 other_user_id UUID REFERENCES users(user_id), first_played_at TIMESTAMPTZ DEFAULT now(),
 last_played_at TIMESTAMPTZ DEFAULT now(), games_together INT DEFAULT 1,
 UNIQUE(user_id,other_user_id), CHECK(user_id <> other_user_id)
);
CREATE TABLE favourite_players (
 favourite_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), user_id UUID REFERENCES users(user_id),
 favourite_user_id UUID REFERENCES users(user_id), created_at TIMESTAMPTZ DEFAULT now(),
 UNIQUE(user_id,favourite_user_id), CHECK(user_id <> favourite_user_id)
);
CREATE TABLE game_history (
 history_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), game_id UUID UNIQUE REFERENCES games(game_id),
 game_type VARCHAR(30), completed_at TIMESTAMPTZ DEFAULT now(), duration_seconds INT, result_summary JSONB DEFAULT '{}'
);
CREATE TABLE game_participants (
 participant_id UUID PRIMARY KEY DEFAULT gen_random_uuid(), game_id UUID REFERENCES games(game_id),
 user_id UUID REFERENCES users(user_id), result VARCHAR(20), score INT DEFAULT 0, role VARCHAR(20),
 UNIQUE(game_id,user_id)
);
CREATE TABLE player_statistics (
 user_id UUID PRIMARY KEY REFERENCES users(user_id), games_played INT DEFAULT 0, wins INT DEFAULT 0,
 losses INT DEFAULT 0, draws INT DEFAULT 0, total_score BIGINT DEFAULT 0,
 current_streak INT DEFAULT 0, best_streak INT DEFAULT 0, duo_missions_completed INT DEFAULT 0
);
CREATE INDEX idx_games_room ON games(room_id);
CREATE INDEX idx_history_completed ON game_history(completed_at DESC);
CREATE INDEX idx_scores_user ON scores(user_id);
