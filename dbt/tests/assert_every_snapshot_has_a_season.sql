-- a snapshot date with live stats but no gameweek list would be dropped from staging without this
with

live as (
    select distinct cast(snapshot_date as date) as snapshot_date
    from {{ source('raw', 'snapshot_live') }}
),

seasons as (
    select * from {{ ref('stg_fpl__snapshot_seasons') }}
),

final as (
    select live.snapshot_date
    from live
    left join seasons
        on live.snapshot_date = seasons.snapshot_date
    where seasons.snapshot_date is null
)

select * from final
