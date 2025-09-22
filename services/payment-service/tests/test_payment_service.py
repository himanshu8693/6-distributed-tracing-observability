"""
Unit tests for Payment Service
Tests payment processing functionality with fraud detection and tracing
"""

import unittest
import json
from unittest.mock import patch, MagicMock
import sys
import os

# Add the parent directory to the path so we can import the app
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestPaymentService(unittest.TestCase):
    
    def setUp(self):
        """Set up test fixtures"""
        # Mock environment variables
        os.environ['REDIS_URL'] = 'redis://localhost:6379/0'
        os.environ['JAEGER_AGENT_HOST'] = 'localhost'
        
        # Import app after setting environment variables
        from app import app
        self.app = app
        self.client = self.app.test_client()
        self.app.config['TESTING'] = True

    def test_health_endpoint(self):
        """Test health check endpoint"""
        response = self.client.get('/health')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'healthy')

    def test_ready_endpoint(self):
        """Test readiness check endpoint"""
        response = self.client.get('/ready')
        self.assertEqual(response.status_code, 200)

    def test_process_payment_success(self):
        """Test successful payment processing"""
        payload = {
            'order_id': 'order_123',
            'amount': 99.99,
            'currency': 'USD',
            'payment_method': {
                'type': 'credit_card',
                'card_number': '4111111111111111',
                'expiry': '12/25',
                'cvv': '123'
            },
            'customer': {
                'id': 'customer_123',
                'email': 'customer@example.com'
            }
        }
        
        response = self.client.post('/payments/process',
                                  data=json.dumps(payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn('payment_id', data)
        self.assertEqual(data['status'], 'completed')

    def test_process_payment_invalid_amount(self):
        """Test payment processing with invalid amount"""
        payload = {
            'order_id': 'order_123',
            'amount': -10.00,  # Invalid negative amount
            'currency': 'USD',
            'payment_method': {
                'type': 'credit_card',
                'card_number': '4111111111111111'
            }
        }
        
        response = self.client.post('/payments/process',
                                  data=json.dumps(payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 400)

    def test_fraud_detection_high_risk(self):
        """Test fraud detection for high-risk transaction"""
        payload = {
            'order_id': 'order_456',
            'amount': 5000.00,  # High amount triggers fraud check
            'currency': 'USD',
            'payment_method': {
                'type': 'credit_card',
                'card_number': '4000000000000002'  # Test card for fraud simulation
            },
            'customer': {
                'id': 'customer_456',
                'email': 'suspicious@example.com'
            }
        }
        
        response = self.client.post('/payments/process',
                                  data=json.dumps(payload),
                                  content_type='application/json')
        
        # Should either complete with fraud check or be flagged
        self.assertIn(response.status_code, [200, 202])  # 202 for pending review

    def test_validate_payment_method(self):
        """Test payment method validation"""
        valid_payload = {
            'type': 'credit_card',
            'card_number': '4111111111111111',
            'expiry': '12/25',
            'cvv': '123'
        }
        
        response = self.client.post('/payments/validate',
                                  data=json.dumps(valid_payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertTrue(data['valid'])

    def test_validate_payment_method_invalid_card(self):
        """Test payment method validation with invalid card"""
        invalid_payload = {
            'type': 'credit_card',
            'card_number': '1234567890123456',  # Invalid card number
            'expiry': '12/25',
            'cvv': '123'
        }
        
        response = self.client.post('/payments/validate',
                                  data=json.dumps(invalid_payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertFalse(data['valid'])

    @patch('redis.Redis')
    def test_get_payment_by_id(self, mock_redis):
        """Test retrieving payment by ID"""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        mock_redis_instance.get.return_value = json.dumps({
            'payment_id': 'pay_123',
            'order_id': 'order_123',
            'amount': 99.99,
            'status': 'completed'
        }).encode()
        
        response = self.client.get('/payments/pay_123')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['payment_id'], 'pay_123')

    @patch('redis.Redis')
    def test_refund_payment(self, mock_redis):
        """Test payment refund processing"""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        mock_redis_instance.get.return_value = json.dumps({
            'payment_id': 'pay_123',
            'status': 'completed',
            'amount': 99.99
        }).encode()
        
        payload = {
            'amount': 50.00,  # Partial refund
            'reason': 'Customer request'
        }
        
        response = self.client.post('/payments/pay_123/refund',
                                  data=json.dumps(payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'refunded')

    def test_metrics_endpoint(self):
        """Test Prometheus metrics endpoint"""
        response = self.client.get('/metrics')
        self.assertEqual(response.status_code, 200)
        metrics_data = response.data.decode()
        self.assertIn('payments_total', metrics_data)
        self.assertIn('payment_processing_duration_seconds', metrics_data)
        self.assertIn('fraud_checks_total', metrics_data)

    def test_webhook_endpoint(self):
        """Test payment provider webhook endpoint"""
        webhook_payload = {
            'event_type': 'payment.completed',
            'payment_id': 'pay_123',
            'status': 'completed',
            'timestamp': '2023-01-01T12:00:00Z'
        }
        
        response = self.client.post('/payments/webhook',
                                  data=json.dumps(webhook_payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 200)

    def test_payment_methods_endpoint(self):
        """Test supported payment methods endpoint"""
        response = self.client.get('/payments/methods')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn('supported_methods', data)
        self.assertIn('credit_card', data['supported_methods'])

if __name__ == '__main__':
    unittest.main()