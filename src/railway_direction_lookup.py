import os
import requests
import csv
import gzip
import pandas as pd
import json
from dotenv import load_dotenv
from helpers import add_next_station_direction, get_hour

# data/ at the repo root, wherever the script is run from
data_dir = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))
raw_dir = os.path.join(data_dir, "raw", "railway")
os.makedirs(raw_dir, exist_ok=True)
smart_path = os.path.join(raw_dir, "smart.json.gz")
stops_path = os.path.join(raw_dir, "out.csv")
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

user = os.getenv("NR_USER")
password = os.getenv("NR_PASS")

CHOSEN_DATE = pd.Timestamp(os.getenv("CHOSEN_DATE"))
DAY_START = int(os.getenv("DAY_START"))
DAY_END = int(os.getenv("DAY_END"))



url = "https://publicdatafeeds.networkrail.co.uk/ntrod/SupportingFileAuthenticate"

r = requests.get(
    url,
    params={"type": "SMART"},
    auth=(user, password),
)

r.raise_for_status()

with open(smart_path, "wb") as f:
    f.write(r.content)

print(f"Saved {smart_path}")

with gzip.open(smart_path, "rt", encoding="utf-8") as f:
    smart_json = json.load(f)


corpus_path = os.path.join(raw_dir, "corpus.json.gz")

r_corpus = requests.get(
    "https://publicdatafeeds.networkrail.co.uk/ntrod/SupportingFileAuthenticate",
    params={"type": "CORPUS"},
    auth=(user, password),
)

r_corpus.raise_for_status()

with open(corpus_path, "wb") as f:
    f.write(r_corpus.content)

with gzip.open(corpus_path, "rt", encoding="utf-8") as f:
    corpus_json = json.load(f)


corpus = pd.json_normalize(corpus_json['TIPLOCDATA'])
print('CORPUS:')
print(corpus.head())
stanox_tiploc = (
    corpus[['STANOX', 'TIPLOC']]
    .dropna()
    .drop_duplicates()
)


smart = pd.json_normalize(smart_json["BERTHDATA"])

"""
print(smart['FROMLINE'].unique())

departures = smart[smart['EVENT'].isin(['B', 'D'])]

departures['direction'] = departures['EVENT'].replace({'B': 'Up','D': 'Down'})

print(departures.head())


departures_with_tiploc = departures.merge(stanox_tiploc, on = 'STANOX', how = 'left')

departures_clean = departures_with_tiploc.rename(columns = {'TIPLOC': 'departure_tiploc'})

print(departures_clean.head())

"""

"""
berth_to_tiploc_lookup = (
    departures_with_tiploc[['FROMBERTH', 'TIPLOC']]
    .dropna()
    .drop_duplicates()
    .rename(columns={
        'FROMBERTH': 'BERTH'
    })
)
"""


# Avoid SettingWithCopyWarning
departures = smart.loc[
    smart['EVENT'].isin(['B', 'D'])
].copy()

departures['direction'] = departures['EVENT'].map({
    'B': 'Up',
    'D': 'Down'
})

# Keep STANOX formatting consistent
smart['STANOX'] = smart['STANOX'].astype('string').str.zfill(5)
corpus['STANOX'] = corpus['STANOX'].astype('string').str.zfill(5)

stanox_tiploc = (
    corpus[['STANOX', 'TIPLOC']]
    .dropna()
    .drop_duplicates()
)

smart_with_tiploc = smart.merge(
    stanox_tiploc,
    on='STANOX',
    how='left',
    validate='many_to_many'
)

berth_to_tiploc_lookup = (
    smart_with_tiploc[
        ['TD', 'FROMBERTH', 'TIPLOC']
    ]
    .dropna(subset=['TD', 'FROMBERTH', 'TIPLOC'])
    .drop_duplicates()
    .rename(columns={
        'FROMBERTH': 'TOBERTH',
        'TIPLOC': 'arrival_tiploc'
    })
)


departures = smart_with_tiploc.loc[
    smart_with_tiploc['EVENT'].isin(['B', 'D'])
].copy()

departures['direction'] = departures['EVENT'].map({
    'B': 'Up',
    'D': 'Down'
})

departures = departures.rename(columns={
    'TIPLOC': 'departure_tiploc'
})

departures = departures.merge(
    berth_to_tiploc_lookup,
    on=['TD', 'TOBERTH'],
    how='left'
)


route_lookup = (
    departures[
        [
            'TD',
            'FROMBERTH',
            'TOBERTH',
            'departure_tiploc',
            'arrival_tiploc',
            'direction'
        ]
    ]
    .dropna(subset=['departure_tiploc', 'arrival_tiploc'])
    .drop_duplicates()
    .reset_index(drop=True)
)

print(route_lookup)

berth_conflicts = (
    berth_to_tiploc_lookup
    .groupby(['TD', 'TOBERTH'])['arrival_tiploc']
    .nunique()
    .loc[lambda x: x > 1]
)

print(berth_conflicts)
print(f"Ambiguous berths: {len(berth_conflicts)}")
"""


departures = departures_clean.merge(berth_to_tiploc_lookup, how = 'left', left_on = 'TOBERTH', right_on = 'BERTH')
departures = departures.rename(columns = {'TIPLOC': 'arrival_tiploc'})

departures = departures[['departure_tiploc', 'arrival_tiploc', 'direction']]
print(departures)

route_lookup = (
    departures[
        ['departure_tiploc', 'arrival_tiploc', 'direction']
    ]
    .drop_duplicates()
    .reset_index(drop=True)
)

print(route_lookup)

direction_check = (
    route_lookup
    .groupby(['departure_tiploc', 'arrival_tiploc'])['direction']
    .nunique()
)

conflicts = direction_check[direction_check > 1]

print(conflicts)
print(f"Conflicting pairs: {len(conflicts)}")

"""