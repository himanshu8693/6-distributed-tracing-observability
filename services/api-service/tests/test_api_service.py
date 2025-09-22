"""
Unit tests for API Service
Tests the main functionality including tracing and metrics
"""

import unittest
import json
from unittest.mock import patch, MagicMock
import sys
import os

# Add the parent directory to the path so we can import the app
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class TestAPIService(unittest.TestCase):
    
    def setUp(self):
        """Set up test fixtures"""
        # Mock environment variables
        os.environ['REDIS_URL'] = 'redis://localhost:6379/0'
        os.environ['JAEGER_AGENT_HOST'] = 'localhost'
        os.environ['JAEGER_AGENT_PORT'] = '6831'
        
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
        self.assertIn('timestamp', data)

    def test_ready_endpoint(self):
        """Test readiness check endpoint"""
        response = self.client.get('/ready')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'ready')

    @patch('redis.Redis')
    def test_api_data_endpoint(self, mock_redis):
        """Test API data endpoint with mocked Redis"""
        # Mock Redis connection
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        mock_redis_instance.get.return_value = b'{"cached": "data"}'
        
        response = self.client.get('/api/data')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn('data', data)
        self.assertIn('timestamp', data)

    def test_metrics_endpoint(self):
        """Test Prometheus metrics endpoint"""
        response = self.client.get('/metrics')
        self.assertEqual(response.status_code, 200)
        self.assertIn('api_requests_total', response.data.decode())
        self.assertIn('api_request_duration_seconds', response.data.decode())

    @patch('redis.Redis')
    def test_user_data_endpoint(self, mock_redis):
        """Test user data endpoint"""
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        mock_redis_instance.hgetall.return_value = {
            b'name': b'John Doe',
            b'email': b'john@example.com'
        }
        
        response = self.client.get('/api/users/123')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn('user_id', data)

    def test_simulate_error_endpoint(self):
        """Test error simulation endpoint"""
        response = self.client.get('/api/error')
        self.assertEqual(response.status_code, 500)
        data = json.loads(response.data)
        self.assertEqual(data['error'], 'Simulated error for testing')

    def test_invalid_endpoint(self):
        """Test non-existent endpoint"""
        response = self.client.get('/api/nonexistent')
        self.assertEqual(response.status_code, 404)

    @patch('requests.post')
    def test_order_creation_flow(self, mock_post):
        """Test order creation with external service call"""
        mock_post.return_value.status_code = 201
        mock_post.return_value.json.return_value = {'order_id': '12345'}
        
        payload = {
            'user_id': '123',
            'items': [{'product_id': 'P001', 'quantity': 2}],
            'total': 99.99
        }
        
        response = self.client.post('/api/orders', 
                                  data=json.dumps(payload),
                                  content_type='application/json')
        self.assertEqual(response.status_code, 201)

if __name__ == '__main__':
    unittest.main()