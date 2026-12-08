import pandas as pd
import os
from dotenv import load_dotenv
from helpers import add_next_station_direction, get_hour
from tnds import download_regions, all_tram_calls, load_light_rail_stations, add_stations

"""
Downloads tram, metro and Underground timetables from the Traveline National
Dataset (TNDS) FTP server, following notebooks/inital_analysis/tram_stations.ipynb.
Needs a free TNDS account: https://www.travelinedata.org.uk/traveline-open-data/traveline-national-dataset/

- Assigns one of N, E, S, W, NE, SE, NW, NE as direction
"""

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# data/ at the repo root, wherever the script is run from:
# downloads go in data/raw/tram (gitignored), results in data/outputs/<CHOSEN_DATE>
data_dir = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))
raw_dir = os.path.join(data_dir, "raw", "tram")
os.makedirs(raw_dir, exist_ok=True)

tnds_user = os.getenv("TNDS_USER")
tnds_password = os.getenv("TNDS_PASS")

CHOSEN_DATE = pd.Timestamp(os.getenv("CHOSEN_DATE"))
DAY_START = int(os.getenv("DAY_START"))
DAY_END = int(os.getenv("DAY_END"))


def format_time(t):
    """Timedelta -> 'HH:MM:SS' (hours can pass 24 for after-midnight calls), or None if missing."""
    if pd.isna(t):
        return None
    secs = int(t.total_seconds())
    return f"{secs // 3600:02d}:{secs % 3600 // 60:02d}:{secs % 60:02d}"


# Download the TNDS regional zips (about 1.45 GB). Zips already in data/ are reused;
# TNDS refreshes weekly, so delete data/raw/tram/*.zip to get current timetables.
print("[1/5] Downloading TNDS regional timetables", flush=True)
download_regions(tnds_user, tnds_password, raw_dir)

# Stop calls on the chosen date for every light rail network
print(f"[2/5] Reading light rail timetables for {CHOSEN_DATE.date()}", flush=True)
data, failed = all_tram_calls(CHOSEN_DATE.date(), raw_dir)
print(f"  {len(data):,} stop calls", flush=True)
if len(failed):
    print(f"{len(failed)} TransXChange files failed to parse:")
    print(failed)

# Group platforms into NaPTAN stations, with names and coordinates
print("[3/5] Matching stops to NaPTAN stations", flush=True)
data = add_stations(data, load_light_rail_stations())
print(f"  {data['station_name'].isna().sum():,} stop calls without a matching station", flush=True)
data["date"] = CHOSEN_DATE.strftime("%Y-%m-%d")
data["arrival"] = data["arrival"].apply(format_time)
data["departure"] = data["departure"].apply(format_time)

# rename/wrangle columns to fit function used by railway data
# journey codes are only unique within a service, so include network and service in the ID
data['train_uid'] = data[['network', 'service_code', 'journey']].astype(str).agg('|'.join, axis=1)
data['date_from'] = data['date']
data['date_to'] = data['date']
data['days_run'] = 3
data['headcode'] = "None"
data["departure_hour"] = data["departure"].apply(get_hour)


print("[4/5] Working out the direction to each next stop", flush=True)
stops = add_next_station_direction(data)

# remove final stops (departure_hour = None)
stops = stops.dropna(subset = ['departure_hour'])

# restrict to daytime only
stops['departure_hour'] = stops['departure_hour'].astype(int)
stops = stops[stops['departure_hour'].between(DAY_START, DAY_END)]

print(f"[5/5] Counting departures per station, hour and direction ({DAY_START:04d}-{DAY_END:04d})", flush=True)

# count how many trams/light rail trains from each station in each direction per hour
direction_counts = (
    stops
    .groupby(["station", "station_name", "departure_hour", "direction"])
    .size()
    .unstack(fill_value = 0)
    .reset_index()
)
direction_counts.columns.name = None

print(direction_counts)


output_dir = os.path.join(data_dir, "outputs", CHOSEN_DATE.strftime("%Y-%m-%d"))
os.makedirs(output_dir, exist_ok=True)
output_path = os.path.join(output_dir, "tram_counts.csv")
direction_counts.to_csv(output_path, index=False)
print(f"Saved {output_path}")
