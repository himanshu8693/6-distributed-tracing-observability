"""
Unit tests for Order Service
Tests order processing functionality with distributed tracing
"""

import unittest
import json
from unittest.mock import patch, MagicMock
import sys
import os

# Add the parent directory to the path so we can import the app
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestOrderService(unittest.TestCase):
    
    def setUp(self):
        """Set up test fixtures"""
        # Mock environment variables
        os.environ['REDIS_URL'] = 'redis://localhost:6379/0'
        os.environ['PAYMENT_SERVICE_URL'] = 'http://localhost:5002'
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

    @patch('redis.Redis')
    def test_create_order_success(self, mock_redis):
        """Test successful order creation"""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        
        payload = {
            'user_id': '12345',
            'items': [
                {'product_id': 'P001', 'quantity': 2, 'price': 29.99},
                {'product_id': 'P002', 'quantity': 1, 'price': 19.99}
            ]
        }
        
        response = self.client.post('/orders', 
                                  data=json.dumps(payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 201)
        data = json.loads(response.data)
        self.assertIn('order_id', data)
        self.assertEqual(data['status'], 'pending')

    def test_create_order_invalid_payload(self):
        """Test order creation with invalid payload"""
        payload = {
            'user_id': '12345'
            # Missing required 'items' field
        }
        
        response = self.client.post('/orders', 
                                  data=json.dumps(payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 400)

    @patch('redis.Redis')
    def test_get_order_by_id(self, mock_redis):
        """Test retrieving order by ID"""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        mock_redis_instance.get.return_value = json.dumps({
            'order_id': 'order_123',
            'user_id': '12345',
            'status': 'confirmed',
            'total': 79.97
        }).encode()
        
        response = self.client.get('/orders/order_123')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['order_id'], 'order_123')

    @patch('redis.Redis')
    def test_get_order_not_found(self, mock_redis):
        """Test retrieving non-existent order"""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        mock_redis_instance.get.return_value = None
        
        response = self.client.get('/orders/nonexistent')
        self.assertEqual(response.status_code, 404)

    @patch('requests.post')
    @patch('redis.Redis')
    def test_process_payment_flow(self, mock_redis, mock_post):
        """Test payment processing flow"""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        mock_redis_instance.get.return_value = json.dumps({
            'order_id': 'order_123',
            'status': 'pending',
            'total': 79.97
        }).encode()
        
        # Mock successful payment response
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            'payment_id': 'pay_123',
            'status': 'completed'
        }
        
        response = self.client.post('/orders/order_123/process-payment')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'payment_processed')

    def test_inventory_check(self):
        """Test inventory checking functionality"""
        payload = {
            'items': [
                {'product_id': 'P001', 'quantity': 2},
                {'product_id': 'P002', 'quantity': 1}
            ]
        }
        
        response = self.client.post('/orders/check-inventory',
                                  data=json.dumps(payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn('availability', data)

    def test_metrics_endpoint(self):
        """Test Prometheus metrics endpoint"""
        response = self.client.get('/metrics')
        self.assertEqual(response.status_code, 200)
        self.assertIn('orders_total', response.data.decode())
        self.assertIn('order_processing_duration_seconds', response.data.decode())

    @patch('redis.Redis')
    def test_cancel_order(self, mock_redis):
        """Test order cancellation"""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        mock_redis_instance.get.return_value = json.dumps({
            'order_id': 'order_123',
            'status': 'pending'
        }).encode()
        
        response = self.client.delete('/orders/order_123')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'cancelled')

if __name__ == '__main__':
    unittest.main()