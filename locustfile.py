"""
Locustfile - Main entry point for Locust QRIS payment tests
This file imports and exposes the user class for Locust to discover
"""
# Import logger to initialize logging
import logger

# Import user class
from payment_qris_user import PaymentQRISUser

# Locust will discover PaymentQRISUser class from this module

