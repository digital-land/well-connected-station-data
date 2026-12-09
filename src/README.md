# Scripts

- `railway_stations.py`: counts National Rail departures per station, per hour, by compass direction.
- `tram_stations.py`: the same for trams, metros and the Underground, downloaded from the Traveline National Dataset (TNDS) FTP server.
- `railway_direction_lookup.py`: work in progress on an Up/Down direction lookup from Network Rail's SMART and CORPUS reference data.
- `helpers.py`: functions shared by the scripts.
- `tnds.py`: downloads and parses the TNDS timetables (copied from `notebooks/inital_analysis/helpers.py`).

## Setup

1. Create an environment and install the dependencies, from the repo root:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Register for the free accounts you need:
   - Railway scripts: [Network Rail Open Data](https://publicdatafeeds.networkrail.co.uk/), then subscribe to the SCHEDULE feed.
   - Tram script: [Traveline National Dataset](https://www.travelinedata.org.uk/traveline-open-data/traveline-national-dataset/), for the FTP login.

3. Copy `src/sample_env.txt` to `src/.env` and fill in your logins. `.env` is gitignored.

## Running

From the repo root:

```bash
python src/railway_stations.py
python src/tram_stations.py
```

Downloads go in `data/raw/` (gitignored) and results in `data/outputs/<CHOSEN_DATE>/`, whichever folder you run from. See [data/README.md](../data/README.md).

The tram script downloads the TNDS regional zips (about 1.45 GB) the first time it runs and reuses them after that. TNDS refreshes weekly, so delete `data/raw/tram/*.zip` to get current timetables.

The railway script works the same way: it reuses `data/raw/railway/CIF_ALL_FULL_DAILY_toc-full.CIF.gz` if it's there, and prints the date Network Rail extracted it. Delete the file to download a current one.
