-- the forecast for the next gameweek, as of the newest snapshot; fpl/forecast.py freezes it before the deadline
with

player_gameweeks as (
    select * from {{ ref('player_gameweeks') }}
),

players as (
    select * from {{ ref('stg_fpl__players') }}
),

gameweeks as (
    select * from {{ ref('stg_fpl__gameweeks') }}
),

fixtures as (
    select * from {{ ref('stg_fpl__fixtures') }}
),

latest_players as (
    select *
    from players
    where snapshot_date = (select max(snapshot_date) from players)
),

next_gameweek as (
    select season, gameweek, deadline_at
    from gameweeks
    where is_next
        and season = (select max(season) from latest_players)
),

team_fixtures as (
    select fixtures.season, fixtures.gameweek, fixtures.home_team_id as team_id
    from fixtures
    union all
    select fixtures.season, fixtures.gameweek, fixtures.away_team_id as team_id
    from fixtures
),

next_fixture_counts as (
    select team_fixtures.team_id, count(*) as fixtures_next
    from team_fixtures
    inner join next_gameweek
        on team_fixtures.season = next_gameweek.season
        and team_fixtures.gameweek = next_gameweek.gameweek
    group by team_fixtures.team_id
),

finished_gameweeks as (
    select gameweeks.season, gameweeks.gameweek
    from gameweeks
    inner join next_gameweek
        on gameweeks.season = next_gameweek.season
    where gameweeks.is_finished
),

recent as (
    -- each player's finished gameweeks, newest first
    select
        player_gameweeks.*,
        row_number() over (
            partition by player_gameweeks.player_code
            order by player_gameweeks.gameweek desc
        ) as gameweeks_ago
    from player_gameweeks
    inner join finished_gameweeks
        on player_gameweeks.season = finished_gameweeks.season
        and player_gameweeks.gameweek = finished_gameweeks.gameweek
),

player_recent as (
    select
        player_code,
        avg(case when gameweeks_ago <= 4 then minutes end) as avg_minutes_last_4,
        avg(case when gameweeks_ago <= 4 then total_points end) as avg_points_last_4,
        sum(case when gameweeks_ago <= 6 then minutes end) as minutes_last_6,
        sum(case when gameweeks_ago <= 6 then total_points end) as points_last_6
    from recent
    group by player_code
),

position_rates as (
    -- points per 90 by position over the same six gameweeks, among players with real minutes
    select
        latest_players.position_id,
        sum(player_recent.points_last_6) * 90.0 / sum(player_recent.minutes_last_6) as points_per_90
    from player_recent
    inner join latest_players
        on player_recent.player_code = latest_players.player_code
    where player_recent.minutes_last_6 >= {{ var('forecast_prior_minutes') }}
    group by latest_players.position_id
),

scored as (
    select
        next_gameweek.season,
        next_gameweek.gameweek,
        next_gameweek.deadline_at,
        latest_players.snapshot_date as as_of_snapshot_date,
        latest_players.player_code,
        latest_players.player_id,
        latest_players.web_name,
        latest_players.position_id,
        latest_players.team_id,
        latest_players.status,
        coalesce(next_fixture_counts.fixtures_next, 0) as fixtures_next,
        case
            when latest_players.status in ('i', 's', 'u', 'n') then 0.0
            else coalesce(latest_players.chance_of_playing_next_round, 100) / 100.0
        end as availability,
        coalesce(player_recent.avg_minutes_last_4, 0) as avg_minutes_last_4,
        coalesce(player_recent.minutes_last_6, 0) as minutes_last_6,
        coalesce(player_recent.points_last_6, 0) as points_last_6,
        position_rates.points_per_90 as position_points_per_90,
        coalesce(player_recent.avg_points_last_4, 0) as baseline_last_4_average,
        latest_players.fpl_expected_points_next as baseline_fpl_expected_points
    from latest_players
    cross join next_gameweek
    left join next_fixture_counts
        on latest_players.team_id = next_fixture_counts.team_id
    left join player_recent
        on latest_players.player_code = player_recent.player_code
    left join position_rates
        on latest_players.position_id = position_rates.position_id
),

final as (
    select
        '{{ var("forecast_model_version") }}' as model_version,
        season,
        gameweek,
        deadline_at,
        as_of_snapshot_date,
        player_code,
        player_id,
        web_name,
        position_id,
        team_id,
        status,
        fixtures_next,
        availability,
        avg_minutes_last_4 * availability * fixtures_next as expected_minutes,
        (points_last_6 + position_points_per_90 * {{ var('forecast_prior_minutes') }} / 90.0)
            * 90.0 / (minutes_last_6 + {{ var('forecast_prior_minutes') }}) as points_per_90,
        avg_minutes_last_4 * availability * fixtures_next / 90.0
            * (points_last_6 + position_points_per_90 * {{ var('forecast_prior_minutes') }} / 90.0)
            * 90.0 / (minutes_last_6 + {{ var('forecast_prior_minutes') }}) as forecast_points,
        baseline_last_4_average,
        baseline_fpl_expected_points
    from scored
)

select * from final
