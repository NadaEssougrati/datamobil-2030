#!/bin/sh
# DataMobil-2030 : lancer l application (Mac / Linux)
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt
python3 -m uvicorn api.main:app --reload
