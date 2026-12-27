import os
import re
import certifi
import airportsdata
import pycountry
import requests
from dotenv import load_dotenv

load_dotenv()

os.environ["SSL_CERT_FILE"] = certifi.where()
os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()

API_KEY = os.getenv("AVIATIONSTACK_API_KEY")

# Default origin when user only says destination, e.g. "Japan trip"
DEFAULT_ORIGIN_IATA = os.getenv("DEFAULT_ORIGIN_IATA", "DEL")

BASE_URL = "https://api.aviationstack.com/v1/flights"

AIRPORTS = airportsdata.load("IATA")

COUNTRY_ALIASES = {
    "usa": "US",
    "u.s.a": "US",
    "america": "US",
    "united states": "US",
    "uk": "GB",
    "u.k": "GB",
    "britain": "GB",
    "england": "GB",
    "uae": "AE",
    "dubai": "AE",
    "south korea": "KR",
    "korea": "KR",
    "russia": "RU",
    "vietnam": "VN",
    "bangladesh": "BD",
    "india": "IN",
    "japan": "JP",
    "china": "CN",
    "malaysia": "MY",
    "thailand": "TH",
    "singapore": "SG",
    "nepal": "NP",
    "sri lanka": "LK",
    "maldives": "MV",
    "indonesia": "ID",
    "philippines": "PH",
    "pakistan": "PK",
    "qatar": "QA",
    "saudi arabia": "SA",
    "turkey": "TR",
    "france": "FR",
    "germany": "DE",
    "italy": "IT",
    "spain": "ES",
    "netherlands": "NL",
    "australia": "AU",
    "canada": "CA",
}

# Preferred airport for country-level search
COUNTRY_MAIN_AIRPORT = {
    "JP": "NRT",
    "BD": "DAC",
    "IN": "DEL",
    "AE": "DXB",
    "US": "JFK",
    "GB": "LHR",
    "SG": "SIN",
    "TH": "BKK",
    "MY": "KUL",
    "CN": "PEK",
    "KR": "ICN",
    "AU": "SYD",
    "CA": "YYZ",
    "FR": "CDG",
    "DE": "FRA",
    "IT": "FCO",
    "ES": "MAD",
    "NL": "AMS",
    "TR": "IST",
    "QA": "DOH",
    "SA": "RUH",
    "NP": "KTM",
    "LK": "CMB",
    "MV": "MLE",
    "ID": "CGK",
    "VN": "HAN",
    "PH": "MNL",
    "PK": "KHI",
    "RU": "SVO",
}

CITY_MAIN_AIRPORT = {
    "dhaka": "DAC",
    "tokyo": "NRT",
    "delhi": "DEL",
    "new delhi": "DEL",
    "mumbai": "BOM",
    "bangalore": "BLR",
    "bengaluru": "BLR",
    "chennai": "MAA",
    "kolkata": "CCU",
    "hyderabad": "HYD",
    "pune": "PNQ",
    "ahmedabad": "AMD",
    "jaipur": "JAI",
    "goa": "GOI",
    "dubai": "DXB",
    "abu dhabi": "AUH",
    "doha": "DOH",
    "singapore": "SIN",
    "bangkok": "BKK",
    "kuala lumpur": "KUL",
    "london": "LHR",
    "new york": "JFK",
    "newyork": "JFK",
    "los angeles": "LAX",
    "san francisco": "SFO",
    "toronto": "YYZ",
    "sydney": "SYD",
    "paris": "CDG",
    "rome": "FCO",
    "istanbul": "IST",
    "seoul": "ICN",
    "beijing": "PEK",
    "shanghai": "PVG",
    "hong kong": "HKG",
    "kathmandu": "KTM",
    "colombo": "CMB",
    "male": "MLE",
    "jakarta": "CGK",
    "hanoi": "HAN",
    "manila": "MNL",
}

def clean_text(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    stop_words = [
        "flight", "flights", "ticket", "tickets", "trip", "travel",
        "plan", "complete", "days", "day", "including", "hotel",
        "hotels", "sightseeing", "under", "budget", "info", "information"
    ]
    words = [w for w in text.split() if w not in stop_words]
    return " ".join(words).strip()

def country_name_to_code(text: str):
    text = clean_text(text)

    if text in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[text]

    try:
        country = pycountry.countries.lookup(text)
        return country.alpha_2
    except LookupError:
        pass

    # Detect country name inside longer text
    for country in pycountry.countries:
        country_name = country.name.lower()
        if country_name in text:
            return country.alpha_2

    for alias, code in COUNTRY_ALIASES.items():
        if alias in text:
            return code

    return None

def airport_country_matches(airport: dict, country_code: str) -> bool:
    airport_country = str(airport.get("country", "")).upper().strip()

    if airport_country == country_code:
        return True

    try:
        country = pycountry.countries.get(alpha_2=country_code)
        if country and airport_country.lower() == country.name.lower():
            return True
    except Exception:
        pass

    return False

def get_best_airport_for_country(country_code: str):
    preferred = COUNTRY_MAIN_AIRPORT.get(country_code)

    if preferred and preferred in AIRPORTS:
        return preferred

    candidates = []

    for iata, airport in AIRPORTS.items():
        if not iata:
            continue

        if airport_country_matches(airport, country_code):
            name = str(airport.get("name", "")).lower()
            city = str(airport.get("city", "")).lower()

            score = 0

            if "international" in name:
                score += 50
            if "intl" in name:
                score += 40
            if "capital" in name:
                score += 20
            if city:
                score += 5

            candidates.append((score, iata))

    if not candidates:
        return None

    candidates.sort(reverse=True)
    return candidates[0][1]

def resolve_location_to_iata(location: str):
    """
    Converts country/city/airport/IATA into IATA code.

    Examples:
    Bangladesh -> DAC
    Japan -> NRT
    Dhaka -> DAC
    Tokyo -> NRT
    DAC -> DAC
    """

    if not location:
        return None

    raw_location = location.strip()

    # Direct IATA code
    if re.fullmatch(r"[A-Za-z]{3}", raw_location):
        code = raw_location.upper()
        if code in AIRPORTS:
            return code

    location_clean = clean_text(raw_location)

    if not location_clean:
        return None

    # City preferred airport
    if location_clean in CITY_MAIN_AIRPORT:
        return CITY_MAIN_AIRPORT[location_clean]

    # Country preferred airport
    country_code = country_name_to_code(location_clean)
    if country_code:
        airport = get_best_airport_for_country(country_code)
        if airport:
            return airport

    # Exact city match from airport database
    city_matches = []

    for iata, airport in AIRPORTS.items():
        city = str(airport.get("city", "")).lower().strip()
        name = str(airport.get("name", "")).lower().strip()

        score = 0

        if city == location_clean:
            score += 100
        elif location_clean in city or (city and city in location_clean):
            score += 50

        if "international" in name:
            score += 10

        if score > 0:
            city_matches.append((score, iata))

    if city_matches:
        city_matches.sort(reverse=True)
        return city_matches[0][1]

    return None

def find_location_mentions(query: str):
    """
    Finds country/city mentions inside a natural language query.
    """
    q = query.lower()
    mentions = []

    # Country aliases
    for alias in COUNTRY_ALIASES:
        if re.search(rf"\b{re.escape(alias)}\b", q):
            mentions.append(alias)

    # Country names
    for country in pycountry.countries:
        name = country.name.lower()
        if re.search(rf"\b{re.escape(name)}\b", q):
            mentions.append(name)

    # City names, longest first so "new delhi" wins over "delhi"
    for city in sorted(CITY_MAIN_AIRPORT, key=len, reverse=True):
        if re.search(rf"\b{re.escape(city)}\b", q):
            mentions.append(city)

    # Remove duplicates, keep order of appearance in query
    unique_mentions = []
    for mention in sorted(set(mentions), key=lambda m: q.find(m)):
        # Skip if already covered by a longer mention at same place
        if any(mention in existing and mention != existing for existing in unique_mentions):
            continue
        unique_mentions.append(mention)

    return unique_mentions

def parse_route(query: str):
    """
    Returns:
    dep_iata, arr_iata

    Examples:
    None, None -> global live flights
    DAC, NRT -> filtered route
    DAC, None -> all flights from DAC
    None, NRT -> all flights to NRT
    """

    q = query.strip()
    q_lower = q.lower()

    global_keywords = [
        "all country",
        "all countries",
        "global flight",
        "global flights",
        "all flight",
        "all flights",
        "live flight",
        "live flights",
    ]

    if any(keyword in q_lower for keyword in global_keywords):
        return None, None

    # Direct IATA route, e.g. DAC to NRT
    codes = re.findall(r"\b[A-Za-z]{3}\b", q)
    codes = [c.upper() for c in codes if c.upper() in AIRPORTS]
    if len(codes) >= 2:
        return codes[0], codes[1]

    # Pattern: from X to Y
    match = re.search(
        r"from\s+(.+?)\s+to\s+(.+?)(?:\s+under|\s+including|\s+for|\s+in|\s*$)",
        q_lower,
    )
    if match:
        origin_text = match.group(1)
        dest_text = match.group(2)
        dep_iata = resolve_location_to_iata(origin_text)
        arr_iata = resolve_location_to_iata(dest_text)
        if dep_iata or arr_iata:
            return dep_iata, arr_iata

    # Pattern: X to Y
    match = re.search(r"(.+?)\s+to\s+(.+?)(?:\s+under|\s+including|\s+for|\s*$)", q_lower)
    if match:
        origin_text = match.group(1)
        dest_text = match.group(2)
        dep_iata = resolve_location_to_iata(origin_text)
        arr_iata = resolve_location_to_iata(dest_text)
        if dep_iata and arr_iata:
            return dep_iata, arr_iata

    # Pattern: Nepal trip from India
    if " from " in q_lower:
        before_from, after_from = q_lower.split(" from ", 1)
        dep_iata = resolve_location_to_iata(after_from)
        mentions_before = find_location_mentions(before_from)
        if dep_iata and mentions_before:
            arr_iata = resolve_location_to_iata(mentions_before[0])
            if arr_iata and arr_iata != dep_iata:
                return dep_iata, arr_iata

    # Fallback: find country/city mentions
    mentions = find_location_mentions(q)

    if len(mentions) >= 2:
        dep_iata = resolve_location_to_iata(mentions[0])
        arr_iata = resolve_location_to_iata(mentions[1])
        return dep_iata, arr_iata

    if len(mentions) == 1:
        arr_iata = resolve_location_to_iata(mentions[0])
        return DEFAULT_ORIGIN_IATA, arr_iata

    return None, None

def format_flight(flight: dict):
    airline = flight.get("airline", {}).get("name") or "Unknown airline"
    flight_number = flight.get("flight", {}).get("iata") or "Unknown flight number"
    status = flight.get("flight_status") or "Unknown"

    dep = flight.get("departure", {}) or {}
    arr = flight.get("arrival", {}) or {}

    dep_airport = dep.get("airport") or "Unknown departure airport"
    dep_iata = dep.get("iata") or "Unknown"
    dep_terminal = dep.get("terminal") or "N/A"
    dep_gate = dep.get("gate") or "N/A"
    dep_scheduled = dep.get("scheduled") or "Unknown"
    dep_delay = dep.get("delay")
    dep_delay_text = f"{dep_delay} minutes" if dep_delay is not None else "N/A"

    arr_airport = arr.get("airport") or "Unknown arrival airport"
    arr_iata = arr.get("iata") or "Unknown"
    arr_terminal = arr.get("terminal") or "N/A"
    arr_gate = arr.get("gate") or "N/A"
    arr_scheduled = arr.get("scheduled") or "Unknown"
    arr_delay = arr.get("delay")
    arr_delay_text = f"{arr_delay} minutes" if arr_delay is not None else "N/A"

    return f"""
Airline: {airline}
Flight: {flight_number}
Status: {status}

Departure:
- Airport: {dep_airport}
- IATA: {dep_iata}
- Terminal: {dep_terminal}
- Gate: {dep_gate}
- Scheduled: {dep_scheduled}
- Delay: {dep_delay_text}

Arrival:
- Airport: {arr_airport}
- IATA: {arr_iata}
- Terminal: {arr_terminal}
- Gate: {arr_gate}
- Scheduled: {arr_scheduled}
- Delay: {arr_delay_text}
""".strip()

def search_flights(query: str, limit: int = 10):
    if not API_KEY:
        return (
            "Flight API error: AVIATIONSTACK_API_KEY is missing.\n"
            "Please add this in your .env file:\n"
            "AVIATIONSTACK_API_KEY=your_api_key_here"
        )

    dep_iata, arr_iata = parse_route(query)

    params = {
        "access_key": API_KEY,
        "limit": min(limit, 100),
    }

    if dep_iata:
        params["dep_iata"] = dep_iata

    if arr_iata:
        params["arr_iata"] = arr_iata

    try:
        response = requests.get(BASE_URL, params=params, timeout=30)
        data = response.json()
    except Exception as e:
        return f"Flight API request failed: {e}"

    if "error" in data:
        error = data.get("error", {})
        return (
            "Flight API returned an error.\n"
            f"Code: {error.get('code', 'Unknown')}\n"
            f"Message: {error.get('message', 'Unknown error')}"
        )

    flight_data = data.get("data", [])

    if not flight_data:
        route_text = f"{dep_iata or 'Any'} -> {arr_iata or 'Any'}"
        return (
            f"No live flight data found ({route_text}).\n"
            "Note: Aviationstack provides live flight status data, not ticket prices. "
            "For actual fare prices, use a flight-pricing API such as Amadeus."
        )

    if dep_iata and arr_iata:
        route_info = f"Live flights from {dep_iata} to {arr_iata}"
    elif dep_iata:
        route_info = f"Live flights from {dep_iata}"
    elif arr_iata:
        route_info = f"Live flights to {arr_iata}"
    else:
        route_info = "Global live flights"

    formatted_flights = [format_flight(flight) for flight in flight_data[:limit]]

    return f"{route_info}\n\n" + "\n\n---\n\n".join(formatted_flights)

if __name__ == "__main__":
    print(search_flights("Plan a 7 days Nepal trip from India"))
    print("\n" + "=" * 80 + "\n")
    print(search_flights("newyork to london"))