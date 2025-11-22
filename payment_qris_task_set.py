"""
Payment QRIS Task Set - Sequential tasks for QRIS payment flow
"""
from locust import SequentialTaskSet, task
import uuid
import random
import string
import os
from datetime import datetime
import json
from faker import Faker
from logger import logger
from webhook_worker import get_webhook_worker


class PaymentQRISTaskSet(SequentialTaskSet):
    """
    Sequential task set for QRIS payment flow
    Tasks execute in order: initiate payment, then check status
    """
    
    def on_start(self):
        """Called when a simulated user starts"""
        # Headers that remain constant for all requests
        # Get from environment variables with fallback to defaults
        merchant_key = os.getenv('MERCHANT_KEY', 'merchant_key')
        api_key = os.getenv('API_KEY', 'api_key')
        
        self.headers = {
            'X-MERCHANT-KEY': merchant_key,
            'X-API-KEY': api_key,
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        # Store transaction IDs for status checking
        self.transaction_ids = []
        # Store transaction data for webhook sending (trx_id -> transaction data)
        self.transaction_data = {}
        # Webhook URL - can be set via environment variable WEBHOOK_URL or defaults to None
        self.webhook_url = os.getenv('WEBHOOK_URL', None)
        # Webhook delay in seconds (time between pending and success webhook)
        self.webhook_delay = int(os.getenv('WEBHOOK_DELAY', '5'))
        # Number of webhook worker threads
        self.webhook_workers = int(os.getenv('WEBHOOK_WORKERS', '2'))
        # Initialize Faker for generating fake data (Indonesian locale for Indonesian names)
        self.faker = Faker('id_ID')
        
        # Initialize webhook worker
        if self.webhook_url:
            self.webhook_worker = get_webhook_worker(
                webhook_url=self.webhook_url,
                delay=self.webhook_delay,
                num_workers=self.webhook_workers
            )
            # Set the HTTP client for the worker (will be set after client is available)
            logger.info(f"Webhook URL configured: {self.webhook_url}")
        else:
            self.webhook_worker = None
            logger.warning("Webhook URL not configured. Set WEBHOOK_URL environment variable to enable webhook sending.")
        
        logger.info("User started")
    
    def build_webhook_payload(self, response_data, ref_trx, amount, customer_phone, customer_name='nama', status='pending'):
        """
        Build webhook payload based on the provided structure
        
        Args:
            response_data: Response data from API
            ref_trx: Reference transaction ID
            amount: Transaction amount
            customer_phone: Customer phone number
            customer_name: Customer name (default: 'nama')
            status: Transaction status - 'pending' or 'success' (default: 'pending')
        """
        # Extract data from response or use defaults
        invoice_id = response_data.get('invoiceId', f'NETZ-INV-M_{ref_trx[:12]}')
        trx_id = response_data.get('trxId', '')
        total_amount = response_data.get('totalAmount', amount)
        fee_amount = response_data.get('feeAmount', '0')
        
        # Calculate net amount (total - fee)
        try:
            total_float = float(str(total_amount).replace(',', ''))
            fee_float = float(str(fee_amount).replace(',', ''))
            net_amount = total_float - fee_float
        except:
            total_float = float(amount)
            fee_float = 0.0
            net_amount = total_float
        
        # Generate RRN (Retrieval Reference Number) - 12 digits
        rrn = ''.join([str(random.randint(0, 9)) for _ in range(12)])
        
        # Generate issuer ID (8 digits)
        issuer_id = '93600814'
        
        # Generate transaction ID (20 digits)
        transaction_id = ''.join([str(random.randint(0, 9)) for _ in range(20)])
        
        # Generate reference ID
        reference_id = f"{rrn}{datetime.now().strftime('%Y%m%d')}{issuer_id}"
        
        # Current date for local transaction date
        local_transaction_date = datetime.now().strftime('%Y%m%d')
        
        # Payment time in ISO format with timezone
        payment_time = datetime.now().strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + '+07:00'
        
        # Build webhook payload
        webhook_payload = {
            "amount": {
                "value": f"{total_float:.2f}",
                "currency": "IDR"
            },
            "feeAmount": {
                "value": f"{fee_float:.2f}",
                "currency": "IDR"
            },
            "netAmount": {
                "value": f"{net_amount:.2f}",
                "currency": "IDR"
            },
            "splitFees": [],
            "isSplitfee": False,
            "additionalInfo": {
                "rrn": rrn,
                "issuerId": issuer_id,
                "qrDetail": {
                    "amount": f"IDR {total_float:.2f}",
                    "issuerId": issuer_id,
                    "netAmount": f"IDR {net_amount:.2f}",
                    "issuerName": "Netzme",
                    "terminalId": "A01",
                    "buyerUserId": f"{issuer_id}{''.join([str(random.randint(0, 9)) for _ in range(16)])}",
                    "customerPan": f"{issuer_id}{''.join([str(random.randint(0, 9)) for _ in range(16)])}",
                    "merchantFee": f"IDR {fee_float:.2f}",
                    "merchantPan": f"{issuer_id}01001083469",
                    "referenceId": reference_id,
                    "acquirerName": "Netzme",
                    "merchantName": "IIS ",
                    "buyerFullname": customer_name,
                    "transactionId": transaction_id,
                    "merchantLocation": "SIMEULUE",
                    "localTransactionDate": local_transaction_date
                },
                "invoiceId": invoice_id,
                "paymentTime": payment_time,
                "paymentMethod": "QRIS",
                "custIdMerchant": f"M_{ref_trx[:12]}",
                "localTrasactionDate": int(local_transaction_date)
            },
            "originalReferenceNo": ref_trx,
            "transactionStatusDesc": "Success" if status == 'success' else "Pending",
            "latestTransactionStatus": "00" if status == 'success' else "01",
            "originalPartnerReferenceNo": trx_id if trx_id else f"TRX-{datetime.now().strftime('%Y.%m.%d')}-{ref_trx[:10].upper()}"
        }
        
        return webhook_payload
    
    def send_webhook(self, webhook_payload, delay=0):
        """
        Enqueue webhook to be sent by background worker
        
        Args:
            webhook_payload: Webhook payload to send
            delay: Delay in seconds before sending (0 for immediate)
        """
        if not self.webhook_worker:
            logger.warning("Webhook worker not configured. Skipping webhook send.")
            return False
        
        # Ensure worker has the client reference
        # In SequentialTaskSet, self.client is available directly
        if self.webhook_worker.client is None and hasattr(self, 'client'):
            self.webhook_worker.set_client(self.client)
        
        # Enqueue webhook task
        self.webhook_worker.enqueue_webhook(webhook_payload, delay=delay)
        return True
    
    @task
    def initiate_payment_qris(self):
        """
        Task to initiate QRIS payment
        Runs first in sequence
        """
        # Generate unique reference transaction ID for each request
        ref_trx = str(uuid.uuid4())
        
        # Generate random amount between 10000 and 100000
        amount = str(random.randint(10000, 100000))
        
        # Generate random phone number
        phone_prefix = random.choice(['081', '082', '083', '085', '087', '088', '089'])
        phone_suffix = ''.join([str(random.randint(0, 9)) for _ in range(9)])
        customer_phone = f"{phone_prefix}{phone_suffix}"
        
        # Generate fake data using Faker
        customer_name = self.faker.name()
        note = self.faker.sentence(nb_words=4, variable_nb_words=True)
        
        # Payload data
        payload = {
            "ref_trx": ref_trx,
            "currency_code": "IDR",
            "amount": amount,
            "expiration_time": 30,
            "note": note,
            "customer_name": customer_name,
            "customer_phone": customer_phone
        }
        
        logger.info(f"Initiate Payment - ref_trx: {ref_trx}, amount: {amount}, phone: {customer_phone}")
        
        # Make POST request
        with self.client.post(
            '/api/v1/initiate-payment-qris',
            json=payload,
            headers=self.headers,
            name='Initiate Payment QRIS',
            catch_response=True
        ) as response:
            if response.status_code == 200 or response.status_code == 201:
                # Try to extract transaction ID and other data from response
                try:
                    response_data = response.json()
                    # Extract trxId from response (at root level based on API response)
                    trx_id = response_data.get('trxId')
                    
                    if trx_id:
                        self.transaction_ids.append(trx_id)
                        # Log additional useful information
                        invoice_id = response_data.get('invoiceId', 'N/A')
                        total_amount = response_data.get('totalAmount', 'N/A')
                        fee_amount = response_data.get('feeAmount', 'N/A')
                        status = response_data.get('status', 'N/A')
                        expired_ts = response_data.get('expiredTs', 'N/A')
                        
                        logger.info(
                            f"Payment initiated successfully - "
                            f"ref_trx: {ref_trx}, trxId: {trx_id}, "
                            f"invoiceId: {invoice_id}, totalAmount: {total_amount}, "
                            f"feeAmount: {fee_amount}, status: {status}, expiredTs: {expired_ts}"
                        )
                        
                        # Get customer_name from payload
                        customer_name = payload.get('customer_name', 'nama')
                        
                        # Store transaction data for later webhook sending
                        self.transaction_data[trx_id] = {
                            'response_data': response_data,
                            'ref_trx': ref_trx,
                            'amount': amount,
                            'customer_phone': customer_phone,
                            'customer_name': customer_name
                        }
                        
                        # Send first webhook with pending status immediately after QRIS generation
                        logger.info(f"Enqueuing pending webhook for trxId: {trx_id}")
                        pending_webhook_payload = self.build_webhook_payload(
                            response_data, ref_trx, amount, customer_phone, customer_name, status='pending'
                        )
                        self.send_webhook(pending_webhook_payload, delay=0)
                        
                        # Schedule success webhook after delay (simulating payment completion)
                        # Using background worker queue
                        logger.info(f"Enqueuing success webhook for trxId: {trx_id} with delay: {self.webhook_delay} seconds")
                        success_webhook_payload = self.build_webhook_payload(
                            response_data, ref_trx, amount, customer_phone, customer_name, status='success'
                        )
                        self.send_webhook(success_webhook_payload, delay=self.webhook_delay)
                    else:
                        logger.warning(f"Payment initiated but trxId not found in response - ref_trx: {ref_trx}")
                        logger.debug(f"Response data: {response_data}")
                except Exception as e:
                    logger.error(f"Error parsing response for ref_trx {ref_trx}: {str(e)}")
                    try:
                        logger.error(f"Response text: {response.text}")
                    except:
                        pass
                response.success()
            else:
                error_msg = f"Initiate Payment failed - ref_trx: {ref_trx}, status: {response.status_code}"
                logger.error(error_msg)
                try:
                    logger.error(f"Response: {response.text}")
                except:
                    pass
                response.failure(f"Status code: {response.status_code}")
    
    @task(3)
    def check_status_payment(self):
        """
        Task to check payment status by transaction ID
        Runs after initiate_payment_qris (3 times)
        """
        # Use stored transaction ID if available, otherwise generate a test one
        if self.transaction_ids:
            trx_id = random.choice(self.transaction_ids)
            logger.info(f"Check Status - Using stored trxId: {trx_id}")
        else:
            # Generate a transaction ID in format: TRX-YYYY.MM.DD-RANDOMSTRING
            date_str = datetime.now().strftime('%Y.%m.%d')
            random_string = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))
            trx_id = f"TRX-{date_str}-{random_string}"
            logger.info(f"Check Status - Using generated trxId: {trx_id}")
        
        # Make GET request
        with self.client.get(
            f'/api/v1/check-status/{trx_id}',
            headers=self.headers,
            name='Check Payment Status',
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    response_data = response.json()
                    # Extract useful information from status response
                    payment_status = response_data.get('status', 'N/A')
                    invoice_id = response_data.get('invoiceId', 'N/A')
                    total_amount = response_data.get('totalAmount', 'N/A')
                    
                    logger.info(
                        f"Check Status successful - trxId: {trx_id}, "
                        f"payment_status: {payment_status}, invoiceId: {invoice_id}, "
                        f"totalAmount: {total_amount}"
                    )
                except Exception as e:
                    logger.info(f"Check Status successful - trxId: {trx_id}, status: {response.status_code}")
                    logger.debug(f"Error parsing status response: {str(e)}")
                response.success()
            else:
                error_msg = f"Check Status failed - trxId: {trx_id}, status: {response.status_code}"
                logger.error(error_msg)
                try:
                    logger.error(f"Response: {response.text}")
                except:
                    pass
                response.failure(f"Status code: {response.status_code}")

