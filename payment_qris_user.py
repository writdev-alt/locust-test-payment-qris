"""
Payment QRIS User - Locust user class for QRIS payment testing
"""
from locust import FastHttpUser, between
from payment_qris_task_set import PaymentQRISTaskSet


class PaymentQRISUser(FastHttpUser):
    """
    Locust user class for testing QRIS payment initiation endpoint
    Uses SequentialTaskSet to execute tasks in order
    """
    wait_time = between(1, 3)  # Wait between 1 and 3 seconds between tasks
    tasks = [PaymentQRISTaskSet]  # Assign the sequential task set

