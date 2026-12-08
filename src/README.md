# Scripts

- `railway_stations.py`: counts National Rail departures per station, per hour, by compass direction.
- `tram_stations.py`: the same for trams, metros and the Underground, from the CSVs in `data/trams/`.
- `railway_direction_lookup.py`: work in progress on an Up/Down direction lookup from Network Rail's SMART and CORPUS reference data.
- `helpers.py`: functions shared by the scripts.

## Setup

1. Create an environment and install the dependencies, from the repo root:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. For the railway scripts, register for a free [Network Rail Open Data](https://publicdatafeeds.networkrail.co.uk/) account and subscribe to the SCHEDULE feed.

3. Copy `src/sample_env.txt` to `src/.env` and fill in your login. `.env` is gitignored.

## Running

From the repo root:

```bash
python src/railway_stations.py
python src/tram_stations.py
```

Downloads are written to `data/` at the repo root, whichever folder you run from. The large downloads (`*.gz`, `out.csv`) are gitignored.
