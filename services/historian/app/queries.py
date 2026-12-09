from enum import Enum

COL_IDX = Enum("COL_IDX", [
    "run_id",
    "player_id",
    "encounter_id",
    "encounter_name",
    "status",
    "team",
    "team_score",
    "encounter_score"
    "seed",
    "reward_monster_id",
    "started_at",
    "ended_at"
], start=0)

SCHEMA = """\
CREATE TABLE IF NOT EXISTS history (
    run_id            UUID                     PRIMARY KEY,
    player_id         UUID                     NOT NULL,
    encounter_id      UUID                     NOT NULL,
    encounter_name    TEXT                     NOT NULL,
    status            TEXT                     NOT NULL CHECK (status IN ('success', 'failure', 'expired', 'abandoned')),
    team              JSON                     NOT NULL,
    team_score        INT,
    encounter_score   INT,
    seed              INT,
    reward_monster_id TEXT,
    started_at        TIMESTAMP WITH TIME ZONE NOT NULL,
    ended_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    CHECK(
        (team_score IS NOT NULL AND encounter_score IS NOT NULL AND seed IS NOT NULL AND (status IN ('success', 'failure')))
        OR
        (team_score IS NULL AND encounter_score IS NULL AND seed IS NULL AND (status IN ('expired', 'abandoned'))) 
    )
)\
"""

GET_HISTORY = """\
SELECT * FROM history
WHERE player_id = %s
LIMIT %s
OFFSET %s\
"""

GET_HISTORY_ITEM = """\
SELECT * FROM history
WHERE run_id = %s\
"""

INSERT_ITEM = """\
INSERT INTO history (
    run_id           ,
    player_id        ,
    encounter_id     ,
    encounter_name   ,
    status           ,
    team             ,
    team_score       ,
    encounter_score  ,
    seed             ,
    reward_monster_id,
    started_at       ,
    ended_at
)
VALUES(
    %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s
)\
"""