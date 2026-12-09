"""
Helpers for counting tram, metro, Underground and railway services per hour

"""


import numpy as np
import pandas as pd


def get_direction(lat: float, lon: float, next_lat: float, next_lon: float) -> str | None:
    """Return the compass direction from the current stop to the next stop."""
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

def add_next_station_direction(df: pd.DataFrame) -> pd.DataFrame:
    """Add the next station's coordinates and compass direction for each journey."""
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

def get_hour(time: str | None) -> str | None:
    """Return the hour of a time as a four-digit string, or None if the time is missing."""
    if pd.isna(time):
        return None

    return str(time).zfill(4)[:2] + "00"

# Columns shared by every output, in this order. Station coordinates are left out: get them by
# joining naptan_code to reference in planning.data.gov.uk's transport-access-node dataset.
OUTPUT_KEYS = ["naptan_code", "station_name", "network"]
DIRECTIONS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def count_departures(stops: pd.DataFrame, date: pd.Timestamp) -> pd.DataFrame:
    """Count departures per station, hour and direction in the standard output format.

    stops needs the OUTPUT_KEYS columns plus departure_hour (an int such as 700) and direction.
    """
    counts = (
        stops
        .groupby(OUTPUT_KEYS + ["departure_hour", "direction"])
        .size()
        .unstack("direction", fill_value=0)
        .reindex(columns=DIRECTIONS, fill_value=0)  # every direction, in compass order
    )
    counts["total"] = counts.sum(axis=1)
    counts = counts.reset_index().sort_values(["naptan_code", "departure_hour"])
    counts.columns.name = None

    counts["departure_hour"] = counts["departure_hour"].map(lambda h: f"{int(h) // 100:02d}:00")
    counts.insert(0, "date", pd.Timestamp(date).strftime("%Y-%m-%d"))
    return counts.reset_index(drop=True)
