-- one row per player per season; player_code stays the same across seasons, player_id does not
with

history_players as (
    select * from {{ ref('stg_history__players') }}
),

snapshot_players as (
    select * from {{ ref('stg_fpl__players') }}
),

snapshot_teams as (
    select * from {{ ref('stg_fpl__teams') }}
),

latest_snapshot_players as (
    -- each season's players as of the newest snapshot of that season
    select *
    from (
        select
            *,
            max(snapshot_date) over (partition by season) as newest_snapshot_date
        from snapshot_players
    ) as ranked
    where snapshot_date = newest_snapshot_date
),

from_snapshots as (
    select
        latest_snapshot_players.season,
        latest_snapshot_players.player_id,
        latest_snapshot_players.player_code,
        latest_snapshot_players.web_name,
        latest_snapshot_players.first_name,
        latest_snapshot_players.second_name,
        latest_snapshot_players.position_id,
        latest_snapshot_players.team_id,
        snapshot_teams.team_code
    from latest_snapshot_players
    left join snapshot_teams
        on latest_snapshot_players.season = snapshot_teams.season
        and latest_snapshot_players.team_id = snapshot_teams.team_id
),

from_history as (
    -- our own snapshots win for any season they cover
    select season, player_id, player_code, web_name, first_name, second_name, position_id, team_id, team_code
    from history_players
    where season not in (select distinct season from from_snapshots)
),

final as (
    select * from from_history
    union all
    select season, player_id, player_code, web_name, first_name, second_name, position_id, team_id, team_code
    from from_snapshots
)

select * from final
