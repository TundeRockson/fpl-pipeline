-- how each frozen forecast did once its gameweek finished, next to the two baselines
with

forecasts as (
    select * from {{ ref('stg_forecasts__frozen') }}
),

player_gameweeks as (
    select * from {{ ref('player_gameweeks') }}
),

gameweeks as (
    select * from {{ ref('stg_fpl__gameweeks') }}
),

actuals as (
    -- a double gameweek has two rows per player
    select season, gameweek, player_code, sum(total_points) as actual_points, sum(minutes) as actual_minutes
    from player_gameweeks
    group by season, gameweek, player_code
),

scored as (
    select
        forecasts.model_version,
        forecasts.season,
        forecasts.gameweek,
        forecasts.frozen_at,
        forecasts.forecast_points,
        forecasts.baseline_last_4_average,
        forecasts.baseline_fpl_expected_points,
        coalesce(actuals.actual_points, 0) as actual_points,
        coalesce(actuals.actual_minutes, 0) > 0 as played
    from forecasts
    inner join gameweeks
        on forecasts.season = gameweeks.season
        and forecasts.gameweek = gameweeks.gameweek
    left join actuals
        on forecasts.season = actuals.season
        and forecasts.gameweek = actuals.gameweek
        and forecasts.player_code = actuals.player_code
    where gameweeks.is_finished
),

by_method as (
    select model_version, season, gameweek, frozen_at, 'forecast' as method,
        forecast_points as predicted, actual_points, played
    from scored
    union all
    select model_version, season, gameweek, frozen_at, 'last 4 average',
        baseline_last_4_average, actual_points, played
    from scored
    union all
    select model_version, season, gameweek, frozen_at, 'FPL expected points',
        baseline_fpl_expected_points, actual_points, played
    from scored
    where baseline_fpl_expected_points is not null
),

final as (
    select
        model_version,
        season,
        gameweek,
        max(frozen_at) as frozen_at,
        method,
        count(*) as players,
        avg(abs(predicted - actual_points)) as mean_absolute_error,
        avg(predicted - actual_points) as mean_error,
        -- most players don't play, which flatters every method, so score those who did on their own too
        sum(case when played then 1 else 0 end) as players_who_played,
        avg(case when played then abs(predicted - actual_points) end) as mean_absolute_error_played,
        sum(predicted) as predicted_points,
        sum(actual_points) as actual_points
    from by_method
    group by model_version, season, gameweek, method
)

select * from final
