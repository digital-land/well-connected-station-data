# Data

```
data/
  raw/                 downloads, gitignored and fetched fresh on every run
    railway/           Network Rail timetable (CIF) and its filtered stops (out.csv)
    tram/              Traveline National Dataset (TNDS) regional zips
  outputs/             results, committed
    <YYYY-MM-DD>/      one folder per timetable date (CHOSEN_DATE)
      railway_counts.csv
      tram_counts.csv
```

## Output columns

Both outputs have the same columns. Each row is one station in one hour, between `DAY_START` and `DAY_END`.

| Column | Description |
|---|---|
| `date` | The timetable date counted (`CHOSEN_DATE`) |
| `naptan_code` | The station's NaPTAN ATCO code: `9100` + TIPLOC for rail (e.g. `9100BRGHTN`), `9400ZZ...` for tram, metro and Underground (e.g. `9400ZZMASTP`). Matches `reference` in the [transport-access-node](https://www.planning.data.gov.uk/dataset/transport-access-node) dataset, which holds each station's location |
| `station_name` | NaPTAN station name |
| `network` | `National Rail`, or the tram/metro network (e.g. `Manchester Metrolink`) |
| `departure_hour` | Start of the hour, e.g. `07:00` covers 07:00 to 07:59 |
| `N`, `NE`, `E`, `SE`, `S`, `SW`, `W`, `NW` | Departures heading in that compass direction, from the bearing to the next stop |
| `total` | Sum of the direction columns |

Running a script again for the same date overwrites that date's outputs.
