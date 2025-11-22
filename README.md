# Locust Test for QRIS Payment API

This project contains Locust load testing scripts for QRIS payment API endpoints:
- Payment initiation
- Payment status checking
- Webhook notification (after QRIS generation)

## Setup

1. Create a virtual environment:
```bash
# Windows
python -m venv venv

# Linux/Mac
python3 -m venv venv
```

2. Activate the virtual environment:
```bash
# Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# Windows (CMD)
venv\Scripts\activate.bat

# Linux/Mac
source venv/bin/activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. (Optional) Configure environment variables:
```bash
# Copy the example environment file
# Windows
copy .env.example .env

# Linux/Mac
cp .env.example .env

# Then edit .env with your actual values
```

## Docker Setup

### Using Docker Compose (Single Container - Recommended for most users)

1. **Configure environment variables**:
   ```bash
   # Copy and edit .env file
   cp .env.example .env
   # Edit .env with your values
   ```

2. **Build and run**:
   ```bash
   docker-compose -f docker-compose.simple.yml up --build
   ```

3. **Access Locust Web UI**:
   - Open browser to `http://localhost:8089`

4. **Run with custom host**:
   ```bash
   LOCUST_HOST=http://your-host.com docker-compose -f docker-compose.simple.yml up
   ```

5. **Stop container**:
   ```bash
   docker-compose -f docker-compose.simple.yml down
   ```

### Using Docker Compose (Distributed - For high load testing)

1. **Configure environment variables**:
   ```bash
   cp .env.example .env
   # Edit .env with your values
   ```

2. **Build and run master + workers**:
   ```bash
   docker-compose up --build
   ```

3. **Access Locust Web UI**:
   - Open browser to `http://localhost:8089`

4. **Scale workers** (for more load):
   ```bash
   docker-compose up --scale locust-worker=3
   ```

5. **Stop containers**:
   ```bash
   docker-compose down
   ```

### Using Docker directly

1. **Build the image**:
   ```bash
   docker build -t locust-qris-test .
   ```

2. **Run container**:
   ```bash
   docker run -p 8089:8089 \
     -v $(pwd)/logs:/app/logs \
     --env-file .env \
     locust-qris-test \
     locust --host=http://ilonapay.test
   ```

3. **Run with custom command**:
   ```bash
   docker run -p 8089:8089 \
     -v $(pwd)/logs:/app/logs \
     --env-file .env \
     locust-qris-test \
     locust --host=http://ilonapay.test --users 10 --spawn-rate 2 --run-time 60s --headless
   ```

## Running Locust

### Basic run (web UI):
```bash
locust --host=http://ilonapay.test
```

Then open your browser to `http://localhost:8089` to access the Locust web interface.

### Command line run (headless):
```bash
locust --host=http://ilonapay.test --users 10 --spawn-rate 2 --run-time 60s --headless
```

### With custom host:
```bash
locust --host=http://your-host.com
```

### With webhook URL (optional):
```bash
# Windows PowerShell
$env:WEBHOOK_URL="http://your-webhook-url.com/webhook"; locust --host=http://ilonapay.test

# Windows CMD
set WEBHOOK_URL=http://your-webhook-url.com/webhook && locust --host=http://ilonapay.test

# Linux/Mac
WEBHOOK_URL=http://your-webhook-url.com/webhook locust --host=http://ilonapay.test
```

## Configuration

### Environment Variables

The project includes a `.env.example` file that you can copy to `.env` and configure:

- **WEBHOOK_URL**: URL where webhook notifications will be sent after QRIS payment generation (optional)

To use environment variables, you can either:
1. Set them directly in your shell before running Locust (see Webhook Configuration section)
2. Use a tool like `python-dotenv` to load `.env` files automatically (requires code modification)

### Environment Variables

The following environment variables can be configured in `.env` file:

- **MERCHANT_KEY**: Merchant key for API authentication (defaults to hardcoded value if not set)
- **API_KEY**: API key for authentication (defaults to hardcoded value if not set)
- **WEBHOOK_URL**: URL where webhook notifications will be sent (optional)
- **WEBHOOK_DELAY**: Delay in seconds between pending and success webhook notifications (default: 5 seconds)
- **WEBHOOK_WORKERS**: Number of background worker threads to process webhook queue (default: 2 workers)

### Default Values

The test uses the following default values:
- **Merchant Key**: `ReQ7LeEpHxLZ71nRfqljOMguYw7e2eAjSgRm9j` (can be overridden via `MERCHANT_KEY` env var)
- **API Key**: `2cVC6sypjr73hrBj9Xr7YOJkiUQ4` (can be overridden via `API_KEY` env var)
- **Currency**: IDR
- **Expiration Time**: 30 seconds

Each request generates:
- Unique `ref_trx` (UUID)
- Random `amount` (between 10,000 and 100,000)
- Random `customer_phone` number

## Webhook Configuration

After successfully generating a QRIS payment, the test can automatically send a webhook notification to a configured URL. The webhook payload follows the standard QRIS payment notification structure.

### Enable Webhook

Set the `WEBHOOK_URL` environment variable to enable webhook sending:

```bash
# Windows PowerShell
$env:WEBHOOK_URL="http://your-webhook-url.com/webhook"

# Windows CMD
set WEBHOOK_URL=http://your-webhook-url.com/webhook

# Linux/Mac
export WEBHOOK_URL=http://your-webhook-url.com/webhook
```

### Webhook Payload Structure

The webhook payload includes:
- Transaction amounts (amount, feeAmount, netAmount)
- Transaction details (RRN, issuerId, invoiceId)
- QRIS details (qrDetail with merchant info, buyer info, etc.)
- Transaction status (Success with status code "00")
- Reference numbers (originalReferenceNo, originalPartnerReferenceNo)

The webhook is sent automatically after each successful QRIS payment initiation. If the webhook URL is not configured, a warning will be logged but the test will continue normally.

## Test Endpoints

### 1. Initiate Payment QRIS
- **Endpoint**: `/api/v1/initiate-payment-qris`
- **Method**: POST
- **Task Weight**: 1 (default)

### 2. Check Payment Status
- **Endpoint**: `/api/v1/check-status/{trx_id}`
- **Method**: GET
- **Task Weight**: 3 (runs 3x more frequently than initiate payment)
- **Transaction ID**: Uses stored transaction IDs from initiate payment responses, or generates test IDs in format `TRX-YYYY.MM.DD-RANDOMSTRING`

### 3. Send Webhook (Automatic)
- **Endpoint**: Configured via `WEBHOOK_URL` environment variable
- **Method**: POST
- **Trigger**: Automatically sent twice after successful QRIS payment initiation:
  1. **Pending webhook**: Sent immediately after QRIS generation (status: "Pending", code: "01")
  2. **Success webhook**: Sent after delay (default: 5 seconds, configurable via `WEBHOOK_DELAY`) (status: "Success", code: "00")
- **Payload**: JSON structure matching QRIS payment notification format
- **Delay**: Configurable via `WEBHOOK_DELAY` environment variable (default: 5 seconds)
- **Queue Management**: Uses background thread workers with a queue system for reliable webhook delivery
- **Workers**: Configurable via `WEBHOOK_WORKERS` environment variable (default: 2 workers)

## Test Parameters

- **Wait time**: 1-3 seconds between requests
- **Task distribution**: Check status runs 3 times more often than initiate payment (simulating real-world usage where status checks are more frequent)

## Logging

All test activities are automatically logged to timestamped log files in the `logs/` directory:
- Log files are named: `locust_test_YYYYMMDD_HHMMSS.log`
- Logs include:
  - Request details (ref_trx, amount, phone numbers)
  - Transaction IDs (trxId) from responses
  - Success/failure status
  - Error messages and response details
  - Webhook sending status and payload details
- Logs are written to both file and console
- Log directory is automatically created if it doesn't exist

## Docker Notes

- **Logs**: Logs are persisted to `./logs` directory via volume mount
- **Environment Variables**: Use `.env` file or pass via `--env-file` flag
- **Network**: For distributed testing, use `docker-compose` with multiple workers
- **Port**: Default Locust web UI port is `8089` (configurable in docker-compose.yml)

