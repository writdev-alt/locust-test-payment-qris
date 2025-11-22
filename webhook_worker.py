"""
Webhook Worker - Background thread worker to manage webhook queue
"""
import queue
import threading
import time
import logging
import json
from typing import Dict, Any, Optional

logger = logging.getLogger('locust_test_payment')


class WebhookWorker:
    """
    Background thread worker to manage webhook queue
    Processes webhook tasks from a queue with configurable delay
    """
    
    def __init__(self, webhook_url: Optional[str] = None, delay: int = 5, num_workers: int = 2):
        """
        Initialize webhook worker
        
        Args:
            webhook_url: URL where webhooks will be sent
            delay: Delay in seconds before processing delayed webhooks
            num_workers: Number of worker threads to process the queue
        """
        self.webhook_url = webhook_url
        self.delay = delay
        self.num_workers = num_workers
        self.queue = queue.Queue()
        self.workers = []
        self.running = False
        self.client = None  # Will be set by the task set
        
    def set_client(self, client):
        """Set the HTTP client for sending webhooks"""
        self.client = client
    
    def start(self):
        """Start the worker threads"""
        if self.running:
            logger.warning("Webhook worker is already running")
            return
        
        self.running = True
        
        # Start worker threads
        for i in range(self.num_workers):
            worker = threading.Thread(
                target=self._worker,
                name=f"WebhookWorker-{i+1}",
                daemon=True
            )
            worker.start()
            self.workers.append(worker)
        
        logger.info(f"Webhook worker started with {self.num_workers} worker threads")
    
    def stop(self):
        """Stop the worker threads"""
        if not self.running:
            return
        
        self.running = False
        
        # Add None sentinels to stop workers
        for _ in range(self.num_workers):
            self.queue.put(None)
        
        # Wait for workers to finish
        for worker in self.workers:
            worker.join(timeout=5)
        
        self.workers.clear()
        logger.info("Webhook worker stopped")
    
    def enqueue_webhook(self, webhook_payload: Dict[str, Any], delay: int = 0):
        """
        Add webhook task to the queue
        
        Args:
            webhook_payload: Webhook payload to send
            delay: Delay in seconds before sending (0 for immediate)
        """
        if not self.running:
            logger.warning("Webhook worker is not running, cannot enqueue webhook")
            return
        
        task = {
            'payload': webhook_payload,
            'delay': delay,
            'timestamp': time.time()
        }
        
        self.queue.put(task)
        logger.debug(f"Webhook task enqueued with delay: {delay} seconds")
    
    def _worker(self):
        """Worker thread that processes webhook tasks from the queue"""
        logger.info(f"Webhook worker thread {threading.current_thread().name} started")
        
        while self.running:
            try:
                # Get task from queue (blocking with timeout)
                task = self.queue.get(timeout=1)
                
                # Check for sentinel (None) to stop worker
                if task is None:
                    break
                
                # Calculate remaining delay
                elapsed = time.time() - task['timestamp']
                remaining_delay = max(0, task['delay'] - elapsed)
                
                # Wait for remaining delay if needed
                if remaining_delay > 0:
                    time.sleep(remaining_delay)
                
                # Send webhook
                if self.client and self.webhook_url:
                    self._send_webhook(task['payload'])
                else:
                    logger.warning("Webhook client or URL not configured, skipping webhook")
                
                # Mark task as done
                self.queue.task_done()
                
            except queue.Empty:
                # Timeout - continue loop
                continue
            except Exception as e:
                logger.error(f"Error in webhook worker thread: {str(e)}")
                if task:
                    self.queue.task_done()
        
        logger.info(f"Webhook worker thread {threading.current_thread().name} stopped")
    
    def _send_webhook(self, webhook_payload: Dict[str, Any]):
        """
        Send webhook using the HTTP client
        
        Args:
            webhook_payload: Webhook payload to send
        """
        if not self.client or not self.webhook_url:
            logger.warning("Webhook client or URL not configured")
            return False
        
        try:
            logger.info(f"Sending webhook to {self.webhook_url}")
            logger.debug(f"Webhook payload: {json.dumps(webhook_payload, indent=2)}")
            
            # Use context manager for proper response handling
            with self.client.post(
                self.webhook_url,
                json=webhook_payload,
                headers={'Content-Type': 'application/json'},
                name='Send Webhook',
                catch_response=True
            ) as response:
                if response.status_code in [200, 201, 202]:
                    logger.info(f"Webhook sent successfully - Status: {response.status_code}")
                    response.success()
                    return True
                else:
                    logger.error(f"Webhook send failed - Status: {response.status_code}, Response: {response.text}")
                    response.failure(f"Status code: {response.status_code}")
                    return False
                
        except Exception as e:
            logger.error(f"Error sending webhook: {str(e)}")
            return False


# Global webhook worker instance
_webhook_worker: Optional[WebhookWorker] = None


def get_webhook_worker(webhook_url: Optional[str] = None, delay: int = 5, num_workers: int = 2) -> WebhookWorker:
    """
    Get or create the global webhook worker instance
    
    Args:
        webhook_url: URL where webhooks will be sent
        delay: Delay in seconds before processing delayed webhooks
        num_workers: Number of worker threads to process the queue
    
    Returns:
        WebhookWorker instance
    """
    global _webhook_worker
    
    if _webhook_worker is None:
        _webhook_worker = WebhookWorker(webhook_url=webhook_url, delay=delay, num_workers=num_workers)
        _webhook_worker.start()
    
    return _webhook_worker

