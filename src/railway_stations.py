import os
import requests
import csv
import gzip
import pandas as pd
from dotenv import load_dotenv
from helpers import add_next_station_direction, get_hour, count_departures

"""
- Assigns one of N, E, S, W, NE, SE, NW, NE as direction
"""

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# data/ at the repo root, wherever the script is run from:
# downloads go in data/raw/railway (gitignored), results in data/outputs/<CHOSEN_DATE>
data_dir = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))
raw_dir = os.path.join(data_dir, "raw", "railway")
os.makedirs(raw_dir, exist_ok=True)
cif_path = os.path.join(raw_dir, "CIF_ALL_FULL_DAILY_toc-full.CIF.gz")
stops_path = os.path.join(raw_dir, "out.csv")

user = os.getenv("NR_USER")
password = os.getenv("NR_PASS")

CHOSEN_DATE = pd.Timestamp(os.getenv("CHOSEN_DATE"))
DAY_START = int(os.getenv("DAY_START"))
DAY_END = int(os.getenv("DAY_END"))

# Import Network Rail data
print("[1/6] Downloading the Network Rail timetable (CIF)", flush=True)
# A CIF file already in data/raw/railway is reused; delete it to download a current one
# (the full extract is refreshed weekly).
if os.path.exists(cif_path):
    print(f"  Using existing {cif_path}", flush=True)
else:
    r = requests.get(
        "https://publicdatafeeds.networkrail.co.uk/ntrod/CifFileAuthenticate",
        params={"type": "CIF_ALL_FULL_DAILY", "day": "toc-full.CIF.gz"},
        auth=(user, password),
        stream=True,
    )
    r.raise_for_status()
    # download to a .part file so an interrupted download isn't mistaken for a complete file
    part_path = cif_path + ".part"
    with open(part_path, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)
    os.replace(part_path, cif_path)
    print(f"  Saved {cif_path} ({os.path.getsize(cif_path) / 1e6:,.0f} MB)", flush=True)

# The header (HD) record holds the date Network Rail extracted the timetable
with gzip.open(cif_path, "rt", encoding="latin-1") as f:
    extract_date = pd.to_datetime(f.readline()[22:28], format="%d%m%y")
print(f"  Timetable extracted on {extract_date.date()}", flush=True)

# Import NaPTAN station data
print("[2/6] Downloading NaPTAN rail stations", flush=True)
naptan = pd.read_csv(
    "https://naptan.api.dft.gov.uk/v1/access-nodes?atcoAreaCodes=910&dataFormat=csv",
    dtype=str,
)

def _public_time(s):
    s = s.strip()
    return "" if s in ("", "0000") else s  # 0000 / blank = no public time


def filter_cif(src, dst):
    """Write permanent (STP=P) schedules' public stops from a CIF file to CSV.

    src can be either a .CIF file or a downloaded .CIF.gz file.
    """
    opener = gzip.open if src.endswith(".gz") else open
    locations = {}  # TIPLOC -> (CRS, station name)

    with (
        opener(src, "rt", encoding="latin-1") as f,
        open(dst, "w", newline="", encoding="utf-8") as out,
    ):
        w = csv.writer(out)

        w.writerow([
            "train_uid",
            "date_from",
            "date_to",
            "days_run",
            "headcode",
            "record",
            "tiploc",
            "crs",
            "name",
            "public_arrival",
            "public_departure",
        ])

        # Current BS record, but only when STP indicator is P
        bs = None

        for line in f:
            rec = line[0:2]

            if rec == "TI":
                tiploc = line[2:9].strip()
                crs = line[53:56].strip()
                name = line[18:44].strip().title()

                locations[tiploc] = (crs, name)

            elif rec == "BS":
                bs = line if line[79:80] == "P" else None

            elif bs is None:
                continue

            elif rec in ("LO", "LI", "LT"):
                tiploc = line[2:9].strip()

                if rec == "LO":
                    arr = ""
                    dep = _public_time(line[15:19])

                elif rec == "LI":
                    arr = _public_time(line[25:29])
                    dep = _public_time(line[29:33])

                else:  # LT
                    arr = _public_time(line[15:19])
                    dep = ""

                if arr or dep:
                    crs, name = locations.get(tiploc, ("", ""))

                    w.writerow([
                        bs[3:9].strip(),    # train UID
                        bs[9:15].strip(),   # date from
                        bs[15:21].strip(),  # date to
                        bs[21:28].strip(),  # days run
                        bs[32:36].strip(),  # headcode
                        rec,
                        tiploc,
                        crs,
                        name,
                        arr,
                        dep,
                    ])

                # LT marks the end of the current schedule
                if rec == "LT":
                    bs = None

def filter_to_date(df, date):
    df = df.copy()
    date = pd.Timestamp(date)

    date_from = pd.to_datetime(df["date_from"].astype(str), format="%y%m%d")
    date_to = pd.to_datetime(df["date_to"].astype(str), format="%y%m%d")

    # CIF days_run is Monday -> Sunday
    day_position = date.weekday()

    valid_date = (
        (date_from <= date)
        & (date_to >= date)
    )

    valid_day = (
        df["days_run"].astype(str).str.zfill(7).str[day_position] == "1"
    )

    return df[valid_date & valid_day].copy()


print("[3/6] Extracting permanent schedules' public stops from the timetable", flush=True)
filter_cif(cif_path, stops_path)

# load in data
stops = pd.read_csv(stops_path, dtype=str)
print(f"  {len(stops):,} stops", flush=True)

stations = pd.DataFrame({
    "tiploc": naptan["ATCOCode"].str.removeprefix("9100"),
    "naptan_code": naptan["ATCOCode"],
    "station_name": naptan["CommonName"].str.removesuffix(" Rail Station"),
    "latitude": naptan["Latitude"].astype(float),
    "longitude": naptan["Longitude"].astype(float),
})


# combine schedules data and stations information
print(f"[4/6] Joining stations and filtering to trains running on {CHOSEN_DATE.date()}", flush=True)
stops_merged = stops.merge(stations, on="tiploc", how="left")

# restrict to one day (keeps or drops whole trains, so each train's stops stay complete)
stops_merged = filter_to_date(stops_merged, CHOSEN_DATE)

# assign departure hour 07:00 -> 0700, 09:59 -> 0900 etc.
stops_merged["departure_hour"] = stops_merged["public_departure"].apply(get_hour)

# Direction needs each train's next stop, so work it out before removing any stops:
# filtering first would drop the next stop of each train's last remaining departure
print("[5/6] Working out the direction to each next stop", flush=True)
stops_merged = add_next_station_direction(stops_merged)

# remove final stop of journeys (departure_hour = None)
stops_merged = stops_merged.dropna(subset = ['departure_hour'])

# restrict to daytime only
stops_merged['departure_hour'] = stops_merged['departure_hour'].astype(int)
stops_merged = stops_merged[stops_merged['departure_hour'].between(DAY_START, DAY_END)]
print(f"  {len(stops_merged):,} departures between {DAY_START:04d} and {DAY_END:04d}", flush=True)
print(f"  {stops_merged['direction'].isna().sum():,} without a direction (next stop has no NaPTAN location)", flush=True)

print("[6/6] Counting departures per station, hour and direction", flush=True)

# count trains in each direction per station per hour
stops_merged["network"] = "National Rail"
direction_counts = count_departures(stops_merged, CHOSEN_DATE)

print(direction_counts.sample(15))

output_dir = os.path.join(data_dir, "outputs", CHOSEN_DATE.strftime("%Y-%m-%d"))
os.makedirs(output_dir, exist_ok=True)
output_path = os.path.join(output_dir, "railway_counts.csv")
direction_counts.to_csv(output_path, index=False)
print(f"Saved {output_path}")
