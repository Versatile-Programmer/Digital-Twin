# =============================================================================
# DITTO-TO-TIMESCALEDB CONSUMER BRIDGE
# =============================================================================
#
# Description:
#   This script acts as a bridge between Eclipse Ditto and a TimescaleDB database.
#   It connects to a RabbitMQ message broker to receive real-time change
#   notifications from a Ditto digital twin. It then parses these messages
#   and inserts the relevant data into a TimescaleDB table for historical storage.
#
# Author: Gemini Assistant
# Version: 1.0.0
#
# To Run This Script:
#   1. Make sure you have the required libraries:
#      pip install pika psycopg2-binary
#   2. Ensure your RabbitMQ and TimescaleDB containers are running.
#   3. Run the script from your terminal:
#      python ditto_consumer.py
#
# =============================================================================

import pika
import psycopg2
import json
import os
import time
import sys

# --- Configuration Section ---
# It's best practice to use environment variables, but we provide defaults for ease of use.

# RabbitMQ Connection Details
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "ditto")
RABBITMQ_PASS = os.getenv("RABBITMQ_PASS", "ditto")
# This queue name is automatically created by the Ditto connection we set up.
# It's named after the connection ID.
QUEUE_NAME = "vitals-to-rabbitmq"

# TimescaleDB Connection Details
DB_NAME = os.getenv("DB_NAME", "sensordata")
DB_USER = os.getenv("DB_USER", "admin")
DB_PASSWORD = os.getenv("DB_PASSWORD", "yourstrongpassword")
DB_HOST = os.getenv("DB_HOST", "localhost") # Use 'analytics-timescaledb' if this script runs in another Docker container
DB_PORT = os.getenv("DB_PORT", "5432")


def get_db_connection():
    """
    Establishes and returns a connection to the TimescaleDB database.
    Includes retry logic in case the database is not ready yet.
    """
    conn = None
    while conn is None:
        try:
            conn = psycopg2.connect(
                dbname=DB_NAME,
                user=DB_USER,
                password=DB_PASSWORD,
                host=DB_HOST,
                port=DB_PORT
            )
            print("✅ Successfully connected to TimescaleDB.")
            return conn
        except psycopg2.OperationalError as e:
            print(f"🔴 Could not connect to TimescaleDB: {e}. Retrying in 5 seconds...")
            time.sleep(5)

def on_message_received(channel, method, properties, body):
    """
    This function is the heart of the consumer. It's called every time a
    message is received from the RabbitMQ queue.
    """
    print("\n--- [ New Message Received ] ---")
    conn = None
    try:
        # Step 1: Decode the message body from bytes to a string, then parse the JSON
        ditto_message = json.loads(body.decode('utf-8'))
        
        # Step 2: Extract the relevant data.
        # Ditto messages have a specific structure. The actual sensor data is usually
        # in the 'value' field, and the twin's ID is in the 'topic' field.
        vitals_data = ditto_message.get('value')
        topic = ditto_message.get('topic', '')
        
        # Validate that the message has the data we expect
        if not vitals_data or not isinstance(vitals_data, dict):
            print("⚠️ Message is malformed or does not contain a 'value' object. Skipping.")
            return
            
        person_id = topic.split('/')[0] # Extracts "com.my-university:person-001"
        print(f"Processing data for Twin ID: {person_id}")
        print(f"Parsed Vitals JSON: {vitals_data}")

        # Step 3: Connect to the database
        conn = get_db_connection()
        
        # Step 4: Prepare and execute the SQL INSERT statement
        with conn.cursor() as cur:
            sql = """
            INSERT INTO person_vitals (time, person_id, heart_rate, body_temperature, systolic_bp, diastolic_bp)
            VALUES (NOW(), %s, %s, %s, %s, %s);
            """
            # Use .get() for safety, so it inserts NULL if a key is missing
            cur.execute(sql, (
                person_id,
                vitals_data.get('heartRate'),
                vitals_data.get('bodyTemperature'),
                vitals_data.get('systolic'),
                vitals_data.get('diastolic')
            ))
            conn.commit()
            print("✅ Successfully wrote data to TimescaleDB.")

    except json.JSONDecodeError:
        print(f"🔴 ERROR: Could not decode JSON from message body: {body}")
    except Exception as e:
        print(f"🔴 An unexpected error occurred: {e}")
    finally:
        # Step 5: Acknowledge the message.
        # This tells RabbitMQ that the message has been successfully processed and
        # can be safely removed from the queue. This is CRITICAL for reliability.
        if channel.is_open:
            channel.basic_ack(delivery_tag=method.delivery_tag)
        if conn:
            conn.close()

def main():
    """
    Main function to set up the RabbitMQ connection and start consuming messages.
    """
    print("🚀 Starting Ditto Consumer Bridge...")
    connection = None
    while True: # Main retry loop for the connection itself
        try:
            print("Attempting to connect to RabbitMQ...")
            credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASS)
            connection = pika.BlockingConnection(
                pika.ConnectionParameters(host=RABBITMQ_HOST, credentials=credentials)
            )
            print("✅ Successfully connected to RabbitMQ.")
            
            channel = connection.channel()
            
            # Ensure the queue exists. 'durable=True' means the queue will survive a broker restart.
            channel.queue_declare(queue=QUEUE_NAME, durable=True)
            
            # Set up the consumer to call our 'on_message_received' function
            channel.basic_consume(queue=QUEUE_NAME, on_message_callback=on_message_received)

            print(f"[*] Waiting for messages on queue '{QUEUE_NAME}'. To exit press CTRL+C")
            channel.start_consuming()

        except pika.exceptions.AMQPConnectionError as e:
            print(f"🔴 RabbitMQ connection failed: {e}. Retrying in 5 seconds...")
            time.sleep(5)
        except KeyboardInterrupt:
            print("\n shutting down gracefully.")
            if connection and connection.is_open:
                connection.close()
            sys.exit(0)
        except Exception as e:
            print(f"🔴 A fatal error occurred: {e}. Restarting connection...")
            time.sleep(5)


if __name__ == '__main__':
    main()
