# Digital Twin for Real-Time Health Monitoring (Prototype)

![Status](https://img.shields.io/badge/status-prototype-green)
![Tech](https://img.shields.io/badge/tech-Docker%2C%20Python%2C%20Ditto-blue)

This project is a prototype of a Digital Twin system designed to monitor, store, and analyze real-time health data for a person. It demonstrates a complete end-to-end data pipeline, from data generation to intelligent analysis and visualization.

The system uses a "direct polling" architecture, where a Python service periodically fetches the latest state from the Digital Twin, performs analysis, updates the twin with insights, and archives the raw data for historical review.

---

## System Architecture

The data flows through the system as follows:

```
[ThingsBoard] ---> [Eclipse Ditto] <--- [Python Polling Service] ---> [TimescaleDB] ---> [Grafana]
 (Data Source)       (Digital Twin)         (The Brain & Bridge)      (Data Archive)    (Dashboard)
```

1.  **ThingsBoard:** Simulates a real-world IoT health monitor, generating vital signs data (heart rate, temperature, etc.).
2.  **Eclipse Ditto:** Acts as the central Digital Twin, always reflecting the latest known state of the person.
3.  **Python Polling Service:** The core of the system. Every 10 seconds, it:
    *   Fetches the latest data from Ditto.
    *   Analyzes the data against simple rules (e.g., is heart rate high?).
    *   Updates Ditto with a new "healthStatus" feature (the feedback loop).
    *   Writes the raw vital signs to a historical database.
4.  **TimescaleDB:** A time-series database for efficiently storing all historical vital signs data.
5.  **Grafana:** A visualization platform that connects to TimescaleDB to display the data on a live dashboard.

---

## Tech Stack

*   **Digital Twin:** Eclipse Ditto
*   **Data Source (Simulation):** ThingsBoard
*   **Data Archive:** TimescaleDB (PostgreSQL)
*   **Visualization:** Grafana
*   **Logic/Polling Service:** Python 3 (with `requests` and `psycopg2-binary`)
*   **Containerization:** Docker & Docker Compose

---

## Prerequisites

Before you begin, ensure you have the following installed:
*   [Docker](https://www.docker.com/get-started)
*   [Docker Compose](https://docs.docker.com/compose/install/)
*   [Python 3](https://www.python.org/downloads/)
*   [Git](https://git-scm.com/downloads/)
*   An API client like [Postman](https://www.postman.com/downloads/)

---

## Quick Start Guide

**Step 1: Clone and Set Up Eclipse Ditto**

It's recommended to run Ditto from its own official setup.

```bash
# Clone the official Ditto repository
git clone https://github.com/eclipse-ditto/ditto.git

# Navigate to the Docker deployment directory
cd ditto/deployment/docker

# Launch the Ditto stack
docker-compose up -d
```

**Step 2: Set Up the Analytics Stack**

In a separate project folder, create the following `docker-compose.yml` file to run TimescaleDB and Grafana.

```yaml
# docker-compose.yml for analytics-stack
version: '3.8'
services:
  timescaledb:
    image: timescale/timescaledb:latest-pg14
    container_name: analytics-timescaledb
    restart: always
    ports: ["5432:5432"]
    environment:
      - POSTGRES_DB=sensordata
      - POSTGRES_USER=admin
      - POSTGRES_PASSWORD=yourstrongpassword
    volumes: [timescaledb_data:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U admin -d sensordata"]
      interval: 10s
      timeout: 5s
      retries: 5
  grafana:
    image: grafana/grafana:latest
    container_name: analytics-grafana
    restart: always
    ports: ["3000:3000"]
    environment:
      - GF_SECURITY_ADMIN_USER=admin
      - GF_SECURITY_ADMIN_PASSWORD=grafanapassword
    volumes: [grafana_data:/var/lib/grafana]
    depends_on: {timescaledb: {condition: service_healthy}}
volumes:
  timescaledb_data: {}
  grafana_data: {}
```

Launch the stack from this folder:
```bash
docker-compose up -d
```

**Step 3: Prepare the Database**

Connect to the TimescaleDB instance (via DBeaver or CLI) and run this SQL to create the table:

```sql
CREATE TABLE person_vitals (
    time TIMESTAMPTZ NOT NULL,
    person_id VARCHAR(255) NOT NULL,
    heart_rate INT,
    body_temperature DOUBLE PRECISION,
    systolic_bp INT,
    diastolic_bp INT
);
SELECT create_hypertable('person_vitals', 'time');
```

**Step 4: Run the Polling Service**

Save the final `ditto_poller.py` script (Version 3.0 - With Analysis) in your analytics folder. Install its dependencies and run it.

```bash
# Install dependencies
pip install requests psycopg2-binary

# Run the service
python3 ditto_poller.py
```

**Step 5: Configure ThingsBoard and Grafana**

*   **ThingsBoard:**
    1.  Create a device (e.g., `person-001`).
    2.  Use the Rule Engine to forward telemetry via a `POST` request to `http://<DOCKER_HOST_IP>:8080/api/2/things/com.my-university:person-001/features/vitals/properties`.
    3.  Use Basic Auth with Ditto's credentials (`ditto`/`ditto`).
*   **Grafana:**
    1.  Log in at `http://localhost:3000` (`admin`/`grafanapassword`).
    2.  Add a PostgreSQL data source pointing to `analytics-timescaledb:5432`.
    3.  Create a dashboard to visualize the data from the `person_vitals` table.

---

