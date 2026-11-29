# CHRIST ShuttleSense - Live Inter-Campus Shuttle Tracker

CIA 3 - MCA411-2 Python Programming (2 MCA B)

A smart dashboard that tracks CHRIST inter-campus shuttle buses (Central, Kengeri,
Bannerghatta Road, Yeshwanthpur) in real time.

## Features
- Live map with moving buses and stops
- Bus status: next stop, occupancy %, delay, speed
- Plan My Trip: ETA and seats left for the next bus at your stop
- Live occupancy trend, route-wise occupancy, hourly demand and peak time
- Alerts for crowded or delayed buses, CSV download

## Note
Bus movement is a simulation (1 tick = 2 minutes). Stop coordinates are approximate.

## Run
    pip install -r requirements.txt
    streamlit run app.py

## Deploy
Push to GitHub, then deploy on share.streamlit.io with `app.py` as the main file.
