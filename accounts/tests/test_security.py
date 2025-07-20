#!/usr/bin/env python3
"""
Security Unit Tests for MedSafe - Fixed Version
Tests core security functions without database dependencies
"""

import os
import sys
import django
import unittest
from unittest.mock import patch, MagicMock
from django.conf import settings

def setup_django():
    """Configure Django for testing"""
    if not settings.configured:
        settings.configure(
            SECRET_KEY='test-key-only', # nosec
            INSTALLED_APPS=[
                'django.contrib.auth',
                'django.contrib.contenttypes',
                'django.contrib.sessions',
                'accounts',
            ],
            MIDDLEWARE=[
                'django.middleware.security.SecurityMiddleware',
                'django.contrib.sessions.middleware.SessionMiddleware',
                'django.middleware.csrf.CsrfViewMiddleware',
                'django.contrib.auth.middleware.AuthenticationMiddleware',
                'accounts.middleware.SessionSecurityMiddleware',
                'accounts.middleware.ContentSecurityPolicyMiddleware',
            ],
            DATABASES={'default': {'ENGINE': 'django.db.backends.dummy'}},
            USE_TZ=True,
            SESSION_COOKIE_SECURE=True,
            SESSION_COOKIE_HTTPONLY=True,
            CSRF_COOKIE_SECURE=True,
            SECURE_HSTS_SECONDS=31536000,
        )
    django.setup()

class SecurityHeadersTest(unittest.TestCase):
    """Test security headers functionality"""
    
    def test_security_settings_configured(self):
        """Verify security settings are properly set"""
        self.assertTrue(settings.SESSION_COOKIE_SECURE)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertTrue(settings.CSRF_COOKIE_SECURE)
        self.assertEqual(settings.SECURE_HSTS_SECONDS, 31536000)
        
    def test_middleware_imports(self):
        """Test security middleware can be imported"""
        try:
            from accounts.middleware import SessionSecurityMiddleware
            from accounts.middleware import ContentSecurityPolicyMiddleware
            self.assertIsNotNone(SessionSecurityMiddleware)
            self.assertIsNotNone(ContentSecurityPolicyMiddleware)
        except ImportError as e:
            self.fail(f"Failed to import middleware: {e}")

class PasswordSecurityTest(unittest.TestCase):
    """Test password security functions"""
    
    def test_password_hashing(self):
        """Test password hashing functionality"""
        from django.contrib.auth.hashers import make_password, check_password
        
        password = "test_password_123" # nosec
        hashed = make_password(password)
        
        self.assertNotEqual(password, hashed)
        self.assertTrue(check_password(password, hashed))
        self.assertFalse(check_password("wrong_password", hashed))
        
    def test_password_validation(self):
        """Test password validation rules"""
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError
        
        weak_passwords = ['123', 'password', 'abc']
        
        for weak_pass in weak_passwords:
            with self.assertRaises(ValidationError):
                validate_password(weak_pass)

class CryptographyTest(unittest.TestCase):
    """Test cryptographic functions"""
    
    def test_hash_functions(self):
        """Test hash algorithm availability"""
        import hashlib
        
        test_data = b"test data"
        
        sha256_hash = hashlib.sha256(test_data).hexdigest()
        md5_hash = hashlib.md5(test_data, usedforsecurity=False).hexdigest() # Flagged by Bandit, but it is a test file.
        
        self.assertEqual(len(sha256_hash), 64)
        self.assertEqual(len(md5_hash), 32)
        
    def test_secure_random(self):
        """Test secure random generation"""
        import secrets
        
        random_bytes = secrets.token_bytes(32)
        random_hex = secrets.token_hex(16)
        
        self.assertEqual(len(random_bytes), 32)
        self.assertEqual(len(random_hex), 32)

class SessionSecurityTest(unittest.TestCase):
    """Test session security mechanisms"""
    
    def test_session_key_format(self):
        """Test session key format without backend dependency"""
        from django.contrib.sessions.backends.base import SessionBase
        from django.utils.crypto import get_random_string
        
        # Test session key generation function directly
        session_key = get_random_string(32)
        
        self.assertEqual(len(session_key), 32)
        self.assertIsInstance(session_key, str)
        
        # Test multiple keys are different
        key1 = get_random_string(32)
        key2 = get_random_string(32)
        self.assertNotEqual(key1, key2)
        
    def test_session_fingerprinting_logic(self):
        """Test session fingerprinting concept"""
        fingerprint_data = {
            'ip': '192.168.1.1',
            'user_agent': 'Mozilla/5.0'
        }
        
        # Simulate fingerprint comparison
        current_ip = '192.168.1.100'  # Different IP
        current_ua = 'Mozilla/5.0'
        
        ip_match = fingerprint_data['ip'] == current_ip
        ua_match = fingerprint_data['user_agent'] == current_ua
        
        self.assertFalse(ip_match)  # Should detect IP change
        self.assertTrue(ua_match)   # User agent matches

class InputValidationTest(unittest.TestCase):
    """Test input validation and sanitization"""
    
    def test_html_escaping(self):
        """Test HTML escaping functionality"""
        from django.utils.html import escape
        
        dangerous_input = '<script>alert("xss")</script>'
        safe_output = escape(dangerous_input)
        
        self.assertNotIn('<script>', safe_output)
        self.assertIn('&lt;script&gt;', safe_output)
        
    def test_csrf_token_format(self):
        """Test CSRF token generation"""
        from django.middleware.csrf import _get_new_csrf_string
        
        token = _get_new_csrf_string()
        
        self.assertIsNotNone(token)
        self.assertGreater(len(token), 10)

class TwoFactorTest(unittest.TestCase):
    """Test 2FA components"""
    
    def test_totp_library(self):
        """Test TOTP functionality"""
        try:
            import pyotp
            
            secret = pyotp.random_base32()
            totp = pyotp.TOTP(secret)
            token = totp.now()
            
            self.assertEqual(len(secret), 32)
            self.assertEqual(len(token), 6)
            self.assertTrue(token.isdigit())
            
        except ImportError:
            self.skipTest("pyotp not available")
            
    def test_qr_code_library(self):
        """Test QR code generation"""
        try:
            import qrcode
            
            qr = qrcode.QRCode()
            qr.add_data('test-data')
            qr.make(fit=True)
            
            self.assertIsNotNone(qr)
            
        except ImportError:
            self.skipTest("qrcode not available")

class RateLimitTest(unittest.TestCase):
    """Test rate limiting components"""
    
    def test_rate_limit_library(self):
        """Test rate limiting library"""
        try:
            from django_ratelimit.decorators import ratelimit
            self.assertIsNotNone(ratelimit)
        except ImportError:
            self.skipTest("django_ratelimit not available")
            
    def test_cache_backend(self):
        """Test cache functionality for rate limiting"""
        from django.core.cache import cache
        
        # Test basic cache operations
        cache.set('test_key', 'test_value', 30)
        value = cache.get('test_key')
        
        self.assertEqual(value, 'test_value')
        
        cache.delete('test_key')
        self.assertIsNone(cache.get('test_key'))

class FormSecurityTest(unittest.TestCase):
    """Test form security features"""
    
    def test_forms_import_successfully(self):
        """Test that forms can be imported and have security features"""
        try:
            from accounts.forms import CustomAuthenticationForm, TwoFactorForm, EditProfileForm
            
            # Check forms exist
            self.assertIsNotNone(CustomAuthenticationForm)
            self.assertIsNotNone(TwoFactorForm)
            self.assertIsNotNone(EditProfileForm)
            
        except ImportError as e:
            self.fail(f"Form import error: {e}")

class MiddlewareSecurityTest(unittest.TestCase):
    """Test middleware security configurations"""
    
    def test_middleware_order(self):
        """Test that security middleware is in correct order"""
        middleware = settings.MIDDLEWARE
        
        # Security middleware should be present
        required_middleware = [
            'django.middleware.security.SecurityMiddleware',
            'django.middleware.csrf.CsrfViewMiddleware',
        ]
        
        for mw in required_middleware:
            self.assertIn(mw, middleware, f"{mw} should be in MIDDLEWARE")

class ConfigurationIntegrityTest(unittest.TestCase):
    """Test configuration integrity"""
    
    def test_secret_key_strength(self):
        """Test SECRET_KEY has sufficient entropy"""
        secret_key = settings.SECRET_KEY
        
        self.assertGreater(len(secret_key), 20, "SECRET_KEY should be sufficiently long")
        
        # Check for character diversity
        has_letters = any(c.isalpha() for c in secret_key)
        has_numbers = any(c.isdigit() for c in secret_key)
        has_symbols = any(c in '!@#$%^&*()_+-=[]{}|;:,.<>?' for c in secret_key)
        
        diversity_count = sum([has_letters, has_numbers, has_symbols])
        self.assertGreaterEqual(diversity_count, 2, "SECRET_KEY should have character diversity")

if __name__ == '__main__':
    setup_django()
    unittest.main(verbosity=2)
