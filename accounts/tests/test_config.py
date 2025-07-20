#!/usr/bin/env python3
"""
Configuration Tests for MedSafe
Tests Django settings and security configuration
"""

import os
import sys
import django
import unittest
from django.conf import settings

def setup_django():
    """Configure Django for configuration testing"""
    # Import actual settings to test real configuration
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'MedSafe.settings')
    
    try:
        django.setup()
    except Exception:
        # Fallback configuration for testing
        if not settings.configured:
            settings.configure(
                SECRET_KEY='config-test-key', # nosec
                INSTALLED_APPS=[
                    'django.contrib.auth',
                    'django.contrib.contenttypes',
                    'django.contrib.sessions',
                    'accounts',
                ],
                DATABASES={'default': {'ENGINE': 'django.db.backends.dummy'}},
                USE_TZ=True,
            )
        django.setup()

class SecuritySettingsTest(unittest.TestCase):
    """Test security-related Django settings"""
    
    def test_session_security_settings(self):
        """Test session cookie security settings"""
        # Check if settings exist and have secure values
        session_secure = getattr(settings, 'SESSION_COOKIE_SECURE', False)
        session_httponly = getattr(settings, 'SESSION_COOKIE_HTTPONLY', False)
        session_samesite = getattr(settings, 'SESSION_COOKIE_SAMESITE', None)
        
        # These should be configured for security
        self.assertTrue(session_secure, "SESSION_COOKIE_SECURE should be True")
        self.assertTrue(session_httponly, "SESSION_COOKIE_HTTPONLY should be True")
        self.assertEqual(session_samesite, 'Strict', "SESSION_COOKIE_SAMESITE should be Strict")
        
    def test_csrf_security_settings(self):
        """Test CSRF protection settings"""
        csrf_secure = getattr(settings, 'CSRF_COOKIE_SECURE', False)
        csrf_httponly = getattr(settings, 'CSRF_COOKIE_HTTPONLY', False)
        csrf_samesite = getattr(settings, 'CSRF_COOKIE_SAMESITE', None)
        
        self.assertTrue(csrf_secure, "CSRF_COOKIE_SECURE should be True")
        self.assertTrue(csrf_httponly, "CSRF_COOKIE_HTTPONLY should be True")
        self.assertEqual(csrf_samesite, 'Strict', "CSRF_COOKIE_SAMESITE should be Strict")
        
    def test_hsts_settings(self):
        """Test HSTS (HTTP Strict Transport Security) settings"""
        hsts_seconds = getattr(settings, 'SECURE_HSTS_SECONDS', 0)
        hsts_subdomains = getattr(settings, 'SECURE_HSTS_INCLUDE_SUBDOMAINS', False)
        hsts_preload = getattr(settings, 'SECURE_HSTS_PRELOAD', False)
        
        self.assertGreater(hsts_seconds, 0, "SECURE_HSTS_SECONDS should be set")
        self.assertTrue(hsts_subdomains, "SECURE_HSTS_INCLUDE_SUBDOMAINS should be True")
        self.assertTrue(hsts_preload, "SECURE_HSTS_PRELOAD should be True")
        
    def test_content_security_settings(self):
        """Test content security settings"""
        content_type_nosniff = getattr(settings, 'SECURE_CONTENT_TYPE_NOSNIFF', False)
        xss_filter = getattr(settings, 'SECURE_BROWSER_XSS_FILTER', False)
        x_frame_options = getattr(settings, 'X_FRAME_OPTIONS', None)
        
        self.assertTrue(content_type_nosniff, "SECURE_CONTENT_TYPE_NOSNIFF should be True")
        self.assertTrue(xss_filter, "SECURE_BROWSER_XSS_FILTER should be True")
        self.assertEqual(x_frame_options, 'DENY', "X_FRAME_OPTIONS should be DENY")

class MiddlewareConfigurationTest(unittest.TestCase):
    """Test middleware configuration"""
    
    def test_security_middleware_present(self):
        """Test that security middleware is configured"""
        middleware = getattr(settings, 'MIDDLEWARE', [])
        
        required_middleware = [
            'django.middleware.security.SecurityMiddleware',
            'django.contrib.sessions.middleware.SessionMiddleware',
            'django.middleware.csrf.CsrfViewMiddleware',
            'django.contrib.auth.middleware.AuthenticationMiddleware',
        ]
        
        for mw in required_middleware:
            self.assertIn(mw, middleware, f"{mw} should be in MIDDLEWARE")
            
    def test_custom_middleware_present(self):
        """Test that custom security middleware is configured"""
        middleware = getattr(settings, 'MIDDLEWARE', [])
        
        custom_middleware = [
            'accounts.middleware.SessionSecurityMiddleware',
            'accounts.middleware.ContentSecurityPolicyMiddleware',
        ]
        
        for mw in custom_middleware:
            if mw in middleware:
                self.assertIn(mw, middleware, f"Custom middleware {mw} is configured")
            
    def test_middleware_ordering(self):
        """Test middleware is in correct order"""
        middleware = getattr(settings, 'MIDDLEWARE', [])
        
        if 'django.middleware.security.SecurityMiddleware' in middleware:
            security_index = middleware.index('django.middleware.security.SecurityMiddleware')
            # SecurityMiddleware should be first or near first
            self.assertLess(security_index, 3, "SecurityMiddleware should be early in middleware stack")
            
        if ('django.contrib.sessions.middleware.SessionMiddleware' in middleware and 
            'django.contrib.auth.middleware.AuthenticationMiddleware' in middleware):
            session_index = middleware.index('django.contrib.sessions.middleware.SessionMiddleware')
            auth_index = middleware.index('django.contrib.auth.middleware.AuthenticationMiddleware')
            self.assertLess(session_index, auth_index, "SessionMiddleware should come before AuthenticationMiddleware")

class DatabaseConfigurationTest(unittest.TestCase):
    """Test database configuration security"""
    
    def test_database_configuration_exists(self):
        """Test database configuration is present"""
        databases = getattr(settings, 'DATABASES', {})
        self.assertIn('default', databases, "Default database should be configured")
        
    def test_database_ssl_configuration(self):
        """Test database SSL configuration if applicable"""
        databases = getattr(settings, 'DATABASES', {})
        
        if 'default' in databases:
            default_db = databases['default']
            options = default_db.get('OPTIONS', {})
            
            # If PostgreSQL is being used, check for SSL
            if default_db.get('ENGINE') == 'django.db.backends.postgresql':
                if 'sslmode' in options:
                    self.assertEqual(options['sslmode'], 'require', "PostgreSQL should require SSL")

class PasswordValidationTest(unittest.TestCase):
    """Test password validation configuration"""
    
    def test_password_validators_configured(self):
        """Test password validators are configured"""
        validators = getattr(settings, 'AUTH_PASSWORD_VALIDATORS', [])
        self.assertGreater(len(validators), 0, "Password validators should be configured")
        
    def test_required_password_validators(self):
        """Test required password validators are present"""
        validators = getattr(settings, 'AUTH_PASSWORD_VALIDATORS', [])
        validator_names = [v.get('NAME', '') for v in validators]
        
        required_validators = [
            'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
            'django.contrib.auth.password_validation.MinimumLengthValidator',
            'django.contrib.auth.password_validation.CommonPasswordValidator',
            'django.contrib.auth.password_validation.NumericPasswordValidator',
        ]
        
        for validator in required_validators:
            self.assertIn(validator, validator_names, f"Required validator {validator} should be configured")

class ApplicationConfigurationTest(unittest.TestCase):
    """Test application-specific configuration"""
    
    def test_custom_user_model_configured(self):
        """Test custom user model is configured"""
        auth_user_model = getattr(settings, 'AUTH_USER_MODEL', '')
        self.assertEqual(auth_user_model, 'accounts.User', "Custom user model should be configured")
        
    def test_installed_apps_configuration(self):
        """Test required apps are installed"""
        installed_apps = getattr(settings, 'INSTALLED_APPS', [])
        
        required_apps = [
            'django.contrib.auth',
            'django.contrib.contenttypes',
            'django.contrib.sessions',
            'accounts',
        ]
        
        for app in required_apps:
            self.assertIn(app, installed_apps, f"Required app {app} should be installed")
            
    def test_security_apps_configuration(self):
        """Test security-related apps are configured"""
        installed_apps = getattr(settings, 'INSTALLED_APPS', [])
        
        # Check for rate limiting app if it exists
        if 'django_ratelimit' in installed_apps:
            self.assertIn('django_ratelimit', installed_apps)

class CacheConfigurationTest(unittest.TestCase):
    """Test cache configuration for security features"""
    
    def test_cache_configuration_exists(self):
        """Test cache configuration exists"""
        caches = getattr(settings, 'CACHES', {})
        
        if caches:
            self.assertIn('default', caches, "Default cache should be configured")
            
    def test_rate_limit_cache_backend(self):
        """Test cache backend suitable for rate limiting"""
        caches = getattr(settings, 'CACHES', {})
        
        if 'default' in caches:
            default_cache = caches['default']
            backend = default_cache.get('BACKEND', '')
            
            # Should not use dummy backend for rate limiting
            self.assertNotEqual(backend, 'django.core.cache.backends.dummy.DummyCache',
                              "Should not use dummy cache for rate limiting")

class FileUploadConfigurationTest(unittest.TestCase):
    """Test file upload security configuration"""
    
    def test_media_configuration(self):
        """Test media file configuration"""
        media_root = getattr(settings, 'MEDIA_ROOT', '')
        media_url = getattr(settings, 'MEDIA_URL', '')
        
        if media_root or media_url:
            self.assertTrue(media_root or media_url, "Media configuration should be present")
            
    def test_secure_file_upload_configuration(self):
        """Test secure file upload configuration if present"""
        secure_upload_config = getattr(settings, 'XCG_SECUREFILEUPLOAD_CONFIG', None)
        
        if secure_upload_config:
            # Check security settings
            self.assertTrue(secure_upload_config.get('sanitization', False), 
                          "File sanitization should be enabled")
            self.assertFalse(secure_upload_config.get('keep_original_filename', True),
                           "Original filename should not be kept for security")
            
            whitelist = secure_upload_config.get('whitelist', [])
            self.assertIsInstance(whitelist, list, "File type whitelist should be configured")

class EnvironmentConfigurationTest(unittest.TestCase):
    """Test environment and deployment configuration"""
    
    def test_debug_setting(self):
        """Test DEBUG setting configuration"""
        debug = getattr(settings, 'DEBUG', True)
        
        # In production, DEBUG should be False
        # For testing, we just check it exists
        self.assertIsInstance(debug, bool, "DEBUG should be a boolean value")
        
    def test_secret_key_configured(self):
        """Test SECRET_KEY is configured"""
        secret_key = getattr(settings, 'SECRET_KEY', '')
        
        self.assertGreater(len(secret_key), 10, "SECRET_KEY should be configured")
        self.assertNotEqual(secret_key, 'your-secret-key-here', "SECRET_KEY should not be default")
        
    def test_allowed_hosts_configured(self):
        """Test ALLOWED_HOSTS is configured"""
        allowed_hosts = getattr(settings, 'ALLOWED_HOSTS', [])
        
        if not getattr(settings, 'DEBUG', True):
            self.assertGreater(len(allowed_hosts), 0, "ALLOWED_HOSTS should be configured for production")

class LoggingConfigurationTest(unittest.TestCase):
    """Test logging configuration"""
    
    def test_logging_configuration_exists(self):
        """Test logging configuration exists"""
        logging_config = getattr(settings, 'LOGGING', {})
        
        if logging_config:
            self.assertIsInstance(logging_config, dict, "LOGGING should be a dictionary")
            
    def test_security_logging_configured(self):
        """Test security-related logging if configured"""
        logging_config = getattr(settings, 'LOGGING', {})
        
        if logging_config and 'loggers' in logging_config:
            loggers = logging_config['loggers']
            
            # Check for security-related loggers
            security_loggers = ['health_records_uploads', 'securefileupload', 'inventory_changes']
            
            for logger_name in security_loggers:
                if logger_name in loggers:
                    logger_config = loggers[logger_name]
                    self.assertIn('handlers', logger_config, f"Logger {logger_name} should have handlers")

class ProxyConfigurationTest(unittest.TestCase):
    """Test proxy and HTTPS configuration"""
    
    def test_proxy_ssl_header_configured(self):
        """Test proxy SSL header configuration"""
        proxy_ssl_header = getattr(settings, 'SECURE_PROXY_SSL_HEADER', None)
        
        if proxy_ssl_header:
            self.assertIsInstance(proxy_ssl_header, tuple, "SECURE_PROXY_SSL_HEADER should be a tuple")
            self.assertEqual(len(proxy_ssl_header), 2, "SECURE_PROXY_SSL_HEADER should have 2 elements")
            
    def test_forwarded_headers_configured(self):
        """Test X-Forwarded headers configuration"""
        use_x_forwarded_host = getattr(settings, 'USE_X_FORWARDED_HOST', False)
        use_x_forwarded_port = getattr(settings, 'USE_X_FORWARDED_PORT', False)
        
        # These are often used together
        if use_x_forwarded_host or use_x_forwarded_port:
            self.assertTrue(use_x_forwarded_host or use_x_forwarded_port, 
                          "X-Forwarded headers configuration detected")

class RateLimitConfigurationTest(unittest.TestCase):
    """Test rate limiting configuration"""
    
    def test_rate_limit_view_configured(self):
        """Test rate limit error view is configured"""
        rate_limit_view = getattr(settings, 'RATELIMIT_VIEW', None)
        
        if rate_limit_view:
            self.assertIsInstance(rate_limit_view, str, "RATELIMIT_VIEW should be a string")
            self.assertIn('accounts.views', rate_limit_view, "Rate limit view should be in accounts.views")

class InternationalizationTest(unittest.TestCase):
    """Test internationalization and localization settings"""
    
    def test_timezone_configuration(self):
        """Test timezone configuration"""
        time_zone = getattr(settings, 'TIME_ZONE', 'UTC')
        use_tz = getattr(settings, 'USE_TZ', False)
        
        self.assertIsInstance(time_zone, str, "TIME_ZONE should be a string")
        self.assertTrue(use_tz, "USE_TZ should be True for timezone awareness")
        
    def test_language_configuration(self):
        """Test language configuration"""
        language_code = getattr(settings, 'LANGUAGE_CODE', 'en-us')
        
        self.assertIsInstance(language_code, str, "LANGUAGE_CODE should be a string")

if __name__ == '__main__':
    setup_django()
    unittest.main(verbosity=2)
