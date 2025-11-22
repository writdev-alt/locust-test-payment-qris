"""
Logging configuration for Locust QRIS payment tests
"""
import logging
import os
from datetime import datetime

# Setup logging directory
log_dir = 'logs'
os.makedirs(log_dir, exist_ok=True)

log_filename = os.path.join(log_dir, f'locust_test_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')

# Create a custom logger for our test
logger = logging.getLogger('locust_test_payment')
logger.setLevel(logging.INFO)

# Remove existing handlers to avoid duplicates
logger.handlers.clear()

# Create file handler
file_handler = logging.FileHandler(log_filename, encoding='utf-8', mode='a')
file_handler.setLevel(logging.INFO)

# Create console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# Create formatter
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

# Add handlers to logger
logger.addHandler(file_handler)
logger.addHandler(console_handler)

# Prevent propagation to root logger to avoid duplicate logs
logger.propagate = False

# Log initial message to verify logging works
logger.info(f"Logging initialized - Log file: {log_filename}")

