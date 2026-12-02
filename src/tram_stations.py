import pandas as pd
import os
from helpers import add_next_station_direction, get_hour
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
CHOSEN_DATE = pd.Timestamp(os.getenv("CHOSEN_DATE"))
DAY_START = int(os.getenv("DAY_START"))
DAY_END = int(os.getenv("DAY_END"))

data = pd.read_csv("data/trams/tram_stop_calls_2026-12-09.csv")


data = data.rename(columns = {'journey': "train_uid"})
data['date_from'] = data['date']
data['date_to'] = data['date']
data['days_run'] = 3
data['headcode'] = "None"
data["departure_hour"] = data["departure"].apply(get_hour)


stops = add_next_station_direction(data)

# remove final stops (departure_hour = None)
stops = stops.dropna(subset = ['departure_hour'])

# restrict to daytime only
stops['departure_hour'] = stops['departure_hour'].astype(int)
stops = stops[stops['departure_hour'].between(DAY_START, DAY_END)]


direction_counts = (
    stops
    .groupby(["station", "station_name", "departure_hour", "direction"])
    .size()
    .unstack(fill_value = 0)
    .reset_index()
)
direction_counts.columns.name = None

print(direction_counts)


