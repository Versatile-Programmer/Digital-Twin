# =============================================================================
# DITTO-TO-TIMESCALEDB POLLING SCRIPT (Version 2.0 - Corrected)
# =============================================================================
# Description:
#   This version corrects the parsing of the twin ID and the nested JSON
#   structure for vital signs.
# =============================================================================

import requests
import psycopg2
import json
import os
import time

# --- Configuration Section ---

# This URL fetches the entire twin, which is more robust for parsing.
DITTO_API_URL = "http://localhost:8080/api/2/things/com.my-university:person-001"
DITTO_USER = "ditto"
DITTO_PASSWORD = "ditto"
POLL_INTERVAL_SECONDS = 10

# TimescaleDB Connection Details
DB_NAME = os.getenv("DB_NAME", "sensordata")
DB_USER = os.getenv("DB_USER", "admin")
DB_PASSWORD = os.getenv("DB_PASSWORD", "yourstrongpassword")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")

# Proxy bypass for university/corporate networks
proxies = { "http": None, "https": None }

def get_db_connection():
    """Establishes and returns a connection to the TimescaleDB database."""
    try:
        conn = psycopg2.connect(
            dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD, host=DB_HOST, port=DB_PORT
        )
        return conn
    except psycopg2.OperationalError as e:
        print(f"🔴 DB_ERROR: Could not connect to TimescaleDB: {e}")
        return None

def fetch_data_from_ditto():
    """Makes an HTTP GET request to Ditto to get the latest twin data."""
    print(f"POLLING: Fetching data from Ditto at {DITTO_API_URL}")
    try:
        response = requests.get(
            DITTO_API_URL, auth=(DITTO_USER, DITTO_PASSWORD), proxies=proxies
        )
        response.raise_for_status() 
        full_twin_data = response.json()
        print(f"POLLING: Successfully received data: {full_twin_data}")
        return full_twin_data
    except Exception as e:
        print(f"🔴 DITTO_ERROR: An error occurred fetching data: {e}")
    return None

def write_to_timescaledb(person_id, vitals_data):
    """Writes the fetched vitals data into the database."""
    conn = None
    try:
        conn = get_db_connection()
        if conn:
            with conn.cursor() as cur:
                sql = """
                INSERT INTO person_vitals (time, person_id, heart_rate, body_temperature, systolic_bp, diastolic_bp)
                VALUES (NOW(), %s, %s, %s, %s, %s);
                """
                cur.execute(sql, (
                    person_id,
                    vitals_data.get('heartRate'),
                    vitals_data.get('bodyTemperature'),
                    vitals_data.get('systolic'),
                    vitals_data.get('diastolic')
                ))
                conn.commit()
                print("✅✅✅ SUCCESS: Data written to TimescaleDB.")
    except Exception as e:
        print(f"🔴 DB_ERROR: An unexpected error occurred while writing to DB: {e}")
    finally:
        if conn:
            conn.close()

def main():
    """Main loop to poll Ditto and write to the database."""
    print("🚀 Starting Ditto Polling Service (Version 2.0)...")

    while True:
        full_twin_data = fetch_data_from_ditto()
        
        if full_twin_data and isinstance(full_twin_data, dict):
            # <-- FIX #1: Extract the correct nested object for vitals
            vitals_properties = full_twin_data.get("features", {}).get("vitals", {}).get("properties", {})
            
            # <-- FIX #2: Extract the correct ID directly from the JSON payload
            person_id = full_twin_data.get("thingId", "unknown:twin")

            if vitals_properties:
                write_to_timescaledb(person_id, vitals_properties)
            else:
                print("SKIPPING: 'vitals.properties' object not found in the fetched JSON.")
        else:
            print("SKIPPING: No valid data was fetched from Ditto in this cycle.")
            
        print(f"SLEEPING: Waiting for {POLL_INTERVAL_SECONDS} seconds until next poll...")
        time.sleep(POLL_INTERVAL_SECONDS)

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\nShutting down poller.")