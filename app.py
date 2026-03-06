import streamlit as st
import pandas as pd
import requests
import pydeck as pdk
import time
import math
from datetime import datetime

st.set_page_config(page_title="Buthidaung Smart Radar", layout="wide")

# ၁။ MRC စာလုံးဒီဇိုင်း
st.markdown("""
    <div style='text-align: center; background: linear-gradient(to right, #1a1a1a, #4b0000); padding: 20px; border-radius: 15px; border: 2px solid #ff4b4b;'>
        <h1 style='color: #ff4b4b; font-family: "Impact", sans-serif; letter-spacing: 10px; margin: 0;'>🛡️ MRC RADAR</h1>
        <p style='color: #cccccc; font-size: 15px;'>ဘူးသီးတောင်မြို့ လေကြောင်းရန် အချက်ပေးစနစ်</p>
    </div><br>
""", unsafe_allow_html=True)

# ဘူးသီးတောင်မြို့ Coordinates (21.05, 92.53)
HOME_LAT = 21.05  
HOME_LON = 92.53
ALERT_RADIUS_KM = 100 # ၈၀ ကီလိုမီတာအတွင်း တည့်တည့်လာမှ အသံမြည်မည်

def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371
    dlat, dlon = math.radians(lat2-lat1), math.radians(lon2-lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def is_heading_towards(p_lat, p_lon, p_track, home_lat, home_lon):
    if p_track is None: return False
    y = math.sin(math.radians(home_lon - p_lon)) * math.cos(math.radians(home_lat))
    x = math.cos(math.radians(p_lat)) * math.sin(math.radians(home_lat)) - \
        math.sin(math.radians(p_lat)) * math.cos(math.radians(home_lat)) * math.cos(math.radians(home_lon - p_lon))
    bearing_to_home = (math.degrees(math.atan2(y, x)) + 360) % 360
    diff = abs(p_track - bearing_to_home)
    if diff > 180: diff = 360 - diff
    return diff <= 25  

def trigger_alarm():
    # ပိုစိတ်ချရသော Siren အသံလင့်ခ်
    siren_url = "https://www.soundjay.com/buttons/beep-01a.mp3" 
    st.components.v1.html(f"""
        <script>
            var audio = new Audio("{siren_url}");
            audio.loop = true;
            audio.play().catch(function(error) {{
                console.log("Autoplay was prevented. Please click anywhere on the page.");
            }});
        </script>
    """, height=0)

def get_data():
    url = "https://opensky-network.org/api/states/all"
    # ဘူးသီးတောင် ပတ်ဝန်းကျင် Area ကို စကင်ဖတ်ရန်
    bounds = {'lamin': 19.5, 'lamax': 22.5, 'lomin': 91.0, 'lomax': 94.0}
    try:
        r = requests.get(url, params=bounds, timeout=10)
        states = r.json().get('states', [])
        return pd.DataFrame(states, columns=['icao24', 'callsign', 'origin', 'time_pos', 'last_con', 'lon', 'lat', 'alt', 'onground', 'vel', 'track', 'ver_rate', 'sensors', 'geo_alt', 'squawk', 'spi', 'pos_src']) if states else pd.DataFrame()
    except: return pd.DataFrame()

df = get_data()

# မြေပုံ Layer သတ်မှတ်ချက်
layers = []
home_marker = pd.DataFrame({'lon': [HOME_LON], 'lat': [HOME_LAT]})
# ဘူးသီးတောင်မြို့နေရာကို အပြာရောင်အစက်ဖြင့် ပြခြင်း
layers.append(pdk.Layer("ScatterplotLayer", data=home_marker, get_position='[lon, lat]', get_color='[0, 150, 255]', get_radius=3000))

if not df.empty:
    df['callsign'] = df['callsign'].str.strip()
    df['dist'] = df.apply(lambda r: calculate_distance(HOME_LAT, HOME_LON, r['lat'], r['lon']), axis=1)
    df['heading_home'] = df.apply(lambda r: is_heading_towards(r['lat'], r['lon'], r['track'], HOME_LAT, HOME_LON), axis=1)
    
    danger_df = df[(df['dist'] <= ALERT_RADIUS_KM) & (df['heading_home'] == True)]
    
    if not danger_df.empty:
        st.markdown(f"""<div style="background-color:#8B0000; padding:20px; border-radius:15px; text-align:center; border: 5px solid yellow; animation: blinker 1s linear infinite;">
            <h1 style="color:white; margin:0;">🚨 သတိပြုရန်! လေယာဉ် ဘူးသီးတောင်သို့ တည့်တည့်လာနီပါရေ! 🚨</h1>
            <p style="color:yellow; font-size:20px;">အကွာအဝေး: {round(danger_df.iloc[0]['dist'], 2)} km</p>
            </div>
            <style> @keyframes blinker {{ 50% {{ opacity: 0.5; }} }} </style>
            """, unsafe_allow_html=True)
        trigger_alarm()
    else:
        st.success("✅ လက်ဟိတွင် အန္တရာယ်ဟိရေ လေယာဉ် မတွိ့သိမ့်ပါ။")

    df['color'] = df.apply(lambda r: [255, 0, 0] if r['heading_home'] and r['dist'] <= ALERT_RADIUS_KM else [255, 255, 0], axis=1)
    layers.append(pdk.Layer("ScatterplotLayer", data=df, get_position='[lon, lat]', get_color='color', get_radius=5000))

# လေယာဉ်မရှိလည်း မြေပုံပေါ်စေခြင်း
view = pdk.ViewState(latitude=HOME_LAT, longitude=HOME_LON, zoom=8.0)
st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view))

if not df.empty:
    st.dataframe(df[['callsign', 'dist', 'heading_home', 'vel']].sort_values('dist'))

st.caption(f"Last Update: {datetime.now().strftime('%H:%M:%S')}")
time.sleep(40)
st.rerun()