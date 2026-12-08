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

Each output counts departures per station, per hour, by compass direction (N, NE, E, SE, S, SW, W, NW), between `DAY_START` and `DAY_END`.

Running a script again for the same date overwrites that date's outputs.
