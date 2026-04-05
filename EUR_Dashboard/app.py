from flask import Flask, render_template
import folium
import pandas as pd
import requests
import time
from folium.plugins import MarkerCluster
from flask import request


app = Flask(__name__)

TOMTOM_API_KEY = "csbEkRT6qBhgpBbF18Rfb7OiUxaf3fwh"

# TEN-T corridor data
ten_t_corridors = {
    "Rhine–Alpine": [
        ("Rotterdam", 51.9225, 4.47917),
        ("Cologne", 50.9375, 6.9603),
        ("Frankfurt", 50.1109, 8.6821),
        ("Basel", 47.5596, 7.5886),
        ("Milan", 45.4642, 9.19),
        ("Genoa", 44.4056, 8.9463),
    ],
        "North Sea–Mediterranean": [
        ("Amsterdam", 52.3676, 4.9041),
        ("Brussels", 50.8503, 4.3517),
        ("Luxembourg", 49.6117, 6.1319),
        ("Lyon", 45.75, 4.85),
        ("Marseille", 43.2965, 5.3698),
    ],
    "Scandinavian–Mediterranean": [
        ("Hamburg", 53.5511, 9.9937),
        ("Munich", 48.1351, 11.5820),
        ("Verona", 45.4384, 10.9916),
        ("Rome", 41.9028, 12.4964),
        ("Palermo", 38.1157, 13.3615),
    ],
    "Atlantic": [
        ("Lisbon", 38.7169, -9.1399),
        ("Madrid", 40.4168, -3.7038),
        ("Bordeaux", 44.8378, -0.5792),
        ("Nantes", 47.2184, -1.5536),
        ("Paris", 48.8566, 2.3522),
    ],
    "Baltic–Adriatic": [
        ("Gdańsk", 54.3520, 18.6466),
        ("Warsaw", 52.2297, 21.0122),
        ("Vienna", 48.2082, 16.3738),
        ("Ljubljana", 46.0569, 14.5058),
        ("Bologna", 44.4949, 11.3426),
    ],
    "Mediterranean": [
        ("Barcelona", 41.3851, 2.1734),
        ("Marseille", 43.2965, 5.3698),
        ("Nice", 43.7102, 7.2620),
        ("Genoa", 44.4056, 8.9463),
        ("Trieste", 45.6495, 13.7768),
        ("Budapest", 47.4979, 19.0402),
    ],
    "Orient–East Med": [
        ("Hamburg", 53.5511, 9.9937),
        ("Berlin", 52.5200, 13.4050),
        ("Prague", 50.0755, 14.4378),
        ("Vienna", 48.2082, 16.3738),
        ("Bratislava", 48.1486, 17.1077),
        ("Budapest", 47.4979, 19.0402),
        ("Sofia", 42.6977, 23.3219),
        ("Thessaloniki", 40.6401, 22.9444),
        ("Athens", 37.9838, 23.7275),
    ],

    "Rhine–Danube": [
        ("Strasbourg", 48.5734, 7.7521),
        ("Stuttgart", 48.7758, 9.1829),
        ("Munich", 48.1351, 11.5820),
        ("Vienna", 48.2082, 16.3738),
        ("Budapest", 47.4979, 19.0402),
        ("Arad", 46.1866, 21.3123),
        ("Bucharest", 44.4268, 26.1025),
        ("Constanța", 44.1598, 28.6348),
    ],

    "North Sea–Baltic": [
        ("Helsinki", 60.1695, 24.9354),
        ("Tallinn", 59.4370, 24.7536),
        ("Riga", 56.9496, 24.1052),
        ("Kaunas", 54.8985, 23.9036),
        ("Warsaw", 52.2297, 21.0122),
        ("Berlin", 52.5200, 13.4050),
        ("Hamburg", 53.5511, 9.9937),
        ("Amsterdam", 52.3676, 4.9041),
        ("Antwerp", 51.2194, 4.4025),
    ],

    "Iberian–Atlantic": [
        ("Porto", 41.1579, -8.6291),
        ("Salamanca", 40.9701, -5.6635),
        ("Madrid", 40.4168, -3.7038),
        ("Zaragoza", 41.6488, -0.8891),
        ("Barcelona", 41.3851, 2.1734),
    ],

    "Scotland–Ireland–Benelux": [
        ("Dublin", 53.3498, -6.2603),
        ("Belfast", 54.5973, -5.9301),
        ("Glasgow", 55.8642, -4.2518),
        ("Edinburgh", 55.9533, -3.1883),
        ("Amsterdam", 52.3676, 4.9041),
        ("Rotterdam", 51.9225, 4.47917),
    ]

    # Add others similarly (shortened here for brevity)
}

# Load truck parking locations
def load_parking_data():
    df = pd.read_csv(r'C:\EUR_Dashboard\data\truckParkingLocationsEurope_N13323_v04.csv')
    return df.dropna(subset=['Latitude', 'Longitude'])

# Get route between two points using TomTom

def get_route(start_lat, start_lon, end_lat, end_lon):
    url = f"https://api.tomtom.com/routing/1/calculateRoute/{start_lat},{start_lon}:{end_lat},{end_lon}/json"
    params = {
        "key": TOMTOM_API_KEY,
        "routeType": "fastest",
        "traffic": "true"
    }
    response = requests.get(url, params=params)
    data = response.json()
    coords = []
    for leg in data["routes"][0]["legs"]:
        for point in leg["points"]:
            coords.append([point["latitude"], point["longitude"]])
    route_length_km = data["routes"][0]["summary"]["lengthInMeters"] / 1000
    return coords, route_length_km

# Get traffic data

def get_traffic_at_point(lat, lon):
    url = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
    params = {
        "point": f"{lat},{lon}",
        "key": TOMTOM_API_KEY
    }
    response = requests.get(url, params=params)
    if response.status_code == 200:
        data = response.json()
        fsd = data.get("flowSegmentData", {})
        return fsd.get("currentSpeed"), fsd.get("freeFlowSpeed")
    return None, None




@app.route('/')
def index():
    show_chargers = request.args.get("show_chargers", "on") == "on"
    m = folium.Map(location=[50, 10], zoom_start=5, control_scale=True)
    selected_corridor = request.args.get('corridor', 'All')
    truck_routes_layer = folium.FeatureGroup(name="Truck Routes")
    truck_parking_layer = folium.FeatureGroup(name="Truck Parking")
    
    # Add parking data
    df = load_parking_data()
    cluster = MarkerCluster().add_to(truck_parking_layer)
    for _, row in df.iterrows():
        folium.Marker(
            location=[row['Latitude'], row['Longitude']],
            popup=f"{row.get('Name', 'Truck Stop')}<br>{row.get('Address', '')}",
            icon=folium.Icon(color='blue', icon='truck', prefix='fa')
        ).add_to(cluster)

    # TEN-T routes
    # TEN-T routes - Filter by selected corridor
        if selected_corridor == 'All':
            corridors_to_render = ten_t_corridors.items()
        else:
            corridors_to_render = [(selected_corridor, ten_t_corridors.get(selected_corridor, []))]

    for corridor, cities in corridors_to_render:

        for i in range(len(cities) - 1):
            city_a, lat_a, lon_a = cities[i]
            city_b, lat_b, lon_b = cities[i + 1]
            try:
                route_coords, route_length_km = get_route(lat_a, lon_a, lat_b, lon_b)
                congestion_ratios = []
                traffic_speeds = []
                for j in range(0, len(route_coords), max(1, len(route_coords)//5)):
                    lat_point, lon_point = route_coords[j]
                    current_speed, free_speed = get_traffic_at_point(lat_point, lon_point)
                    time.sleep(0.2)
                    if current_speed and free_speed:
                        ratio = current_speed / free_speed if free_speed else 1
                        congestion_ratios.append(ratio)
                        traffic_speeds.append(current_speed)

                if congestion_ratios:
                    avg_congestion_ratio = 1 - (sum(congestion_ratios) / len(congestion_ratios))
                    avg_speed = sum(traffic_speeds) / len(traffic_speeds)
                    base = 50
                    length_weight = 1.5
                    congestion_weight = 5.0
                    estimated_trucks = base + (length_weight * route_length_km) + (congestion_weight * avg_congestion_ratio * 100)
                    estimated_trucks = int(max(100, min(estimated_trucks, 1000)))
                    color = "green" if avg_congestion_ratio < 0.2 else "orange" if avg_congestion_ratio < 0.6 else "red"
                    tooltip = f"{city_a} → {city_b} ({corridor})\nSpeed: {avg_speed:.1f} km/h\nEst. Trucks: {estimated_trucks}"
                else:
                    color = "gray"
                    tooltip = f"{city_a} → {city_b} ({corridor})\nTraffic: N/A"

                folium.PolyLine(
                    locations=route_coords,
                    color=color,
                    weight=5,
                    opacity=0.8,
                    tooltip=tooltip
                ).add_to(truck_routes_layer)

            except Exception as e:
                print(f"Failed {city_a} → {city_b}: {e}")
            folium.Marker([lat_a, lon_a], popup=f"{city_a} ({corridor})").add_to(truck_routes_layer)
            if i == len(cities) - 2:
                folium.Marker([lat_b, lon_b], popup=f"{city_b} ({corridor})").add_to(truck_routes_layer)



    charger_df = pd.read_csv(r'C:\EUR_Dashboard\data\1.csv')
    charger_layer = folium.FeatureGroup(name="Optimal Chargers", show=show_chargers, control=False)
    for _, row in charger_df.iterrows():
        folium.Marker(
            location=[row['Latitude'], row['Longitude']],
            popup=row['Name'],
            icon=folium.Icon(color='red', icon='bolt', prefix='fa')
        ).add_to(charger_layer)
    charger_layer.add_to(m)

    map_html = m._repr_html_()
    # Pass coordinates as JSON for client-side toggling
    charger_coords = charger_df[['Name', 'Latitude', 'Longitude']].to_dict(orient='records')





    truck_routes_layer.add_to(m)
    truck_parking_layer.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    from markupsafe import Markup
    map_html = m._repr_html_()
    return render_template("index.html", folium_map=Markup(map_html),
                           charger_coords=charger_coords,
                           show_chargers=show_chargers)


if __name__ == '__main__':
    app.run(debug=True)
