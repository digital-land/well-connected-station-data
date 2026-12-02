import os
import requests
import csv
import gzip
import pandas as pd
import numpy as np
from dotenv import load_dotenv

data_dir = "../../data/"
os.makedirs(data_dir, exist_ok=True)
cif_path = os.path.join(data_dir, "CIF_ALL_FULL_DAILY_toc-full.CIF.gz")
stops_path = os.path.join(data_dir, "out.csv")
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

user = os.getenv("NR_USER")
password = os.getenv("NR_PASS")

CHOSEN_DATE = pd.Timestamp("2026-10-14")
DAY_START = 700
DAY_END = 1900

# Import Network Rail data
r = requests.get(
    "https://publicdatafeeds.networkrail.co.uk/ntrod/CifFileAuthenticate",
    params={"type": "CIF_ALL_FULL_DAILY", "day": "toc-full.CIF.gz"},
    auth=(user, password),
    stream=True,
)
r.raise_for_status()
with open(cif_path, "wb") as f:
    for chunk in r.iter_content(1 << 20):
        f.write(chunk)
print(f"Saved {cif_path}")

# Import NaPTAN station data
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

filter_cif(cif_path, stops_path)

stops = pd.read_csv(stops_path, dtype=str)



stations = pd.DataFrame({
    "tiploc": naptan["ATCOCode"].str.removeprefix("9100"),
    "station_name": naptan["CommonName"].str.removesuffix(" Rail Station"),
    "latitude": naptan["Latitude"].astype(float),
    "longitude": naptan["Longitude"].astype(float),
})

stops_merged = stops.merge(stations, on="tiploc", how="left")

def get_direction(lat, lon, next_lat, next_lon):
    if pd.isna([lat, lon, next_lat, next_lon]).any():
        return None

    lat1 = np.radians(lat)
    lat2 = np.radians(next_lat)
    delta_lon = np.radians(next_lon - lon)

    # Calculate bearing
    x = np.sin(delta_lon) * np.cos(lat2)

    y = (
        np.cos(lat1) * np.sin(lat2)
        - np.sin(lat1) * np.cos(lat2) * np.cos(delta_lon)
    )

    bearing = np.degrees(np.arctan2(x, y))
    bearing = (bearing + 360) % 360

    # Convert bearing into one of 8 directions
    directions = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]

    index = int((bearing + 22.5) // 45) % 8

    return directions[index]


def add_next_station_direction(df):
    df = df.copy()

    journey_cols = [
        "train_uid",
        "date_from",
        "date_to",
        "days_run",
        "headcode"
    ]

    grouped = df.groupby(journey_cols)

    df["next_station"] = grouped["station_name"].shift(-1)
    df["next_station_latitude"] = grouped["latitude"].shift(-1)
    df["next_station_longitude"] = grouped["longitude"].shift(-1)

    df["direction"] = df.apply(
        lambda row: get_direction(
            row["latitude"],
            row["longitude"],
            row["next_station_latitude"],
            row["next_station_longitude"]
        ),
        axis=1
    )

    return df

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

def get_hour(time):
    if pd.isna(time):
        return None

    return str(time).zfill(4)[:2] + "00"

stops_merged["departure_hour"] = stops_merged["public_departure"].apply(get_hour)

# remove final stops (departure_hour = None)
stops_merged = stops_merged.dropna(subset = ['departure_hour'])

# restrict to daytime only
stops_merged['departure_hour'] = stops_merged['departure_hour'].astype(int)
stops_merged = stops_merged[stops_merged['departure_hour'].between(DAY_START, DAY_END)]


stops_merged = filter_to_date(stops_merged, CHOSEN_DATE)
stops_merged = add_next_station_direction(stops_merged)




direction_counts = (
    stops_merged
    .groupby(["tiploc", "station_name", "departure_hour", "direction"])
    .size()
    .unstack(fill_value = 0)
    .reset_index()
)
direction_counts.columns.name = None

print(direction_counts.sample(15))

