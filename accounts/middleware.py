from django.shortcuts import redirect
import base64, os

class SessionSecurityMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Only check for authenticated users
        if request.user.is_authenticated:
            fp_ip = request.session.get('fp_ip')
            fp_ua = request.session.get('fp_ua')
            cur_ip = request.META.get('REMOTE_ADDR')
            cur_ua = request.META.get('HTTP_USER_AGENT', '')

            # If mismatch, kill the session and force login
            if (fp_ip and fp_ip != cur_ip) or (fp_ua and fp_ua != cur_ua):
                request.session.flush()
                return redirect('login')

        return self.get_response(request)

def generate_nonce():
    return base64.b64encode(os.urandom(16)).decode()

class ContentSecurityPolicyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        nonce = generate_nonce()
        request.csp_nonce = nonce  # Pass nonce to templates

        response = self.get_response(request)
        response['Content-Security-Policy'] = (
            f"default-src 'self'; "
            f"script-src 'self' 'nonce-{nonce}' https://www.google.com https://www.gstatic.com https://www.recaptcha.net https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
            f"style-src 'self' 'nonce-{nonce}' https://cdn.jsdelivr.net; "
            f"img-src 'self' data: https://www.gstatic.com https://www.google.com; "
            f"font-src 'self' https://cdn.jsdelivr.net; "
            f"frame-src https://www.google.com https://www.recaptcha.net; "
            f"connect-src 'self'; "
            f"object-src 'none'; "
            f"base-uri 'self'; "
            f"form-action 'self'; "
            f"frame-ancestors 'none';"
        )

        #Fixing OWASP ZAP error 1
        response['Cross-Origin-Resource-Policy'] = 'same-origin'
        
        #Fixing OWASP ZAP error 2
        response['Cross-Origin-Embedder-Policy'] = 'require-corp'

        #Fixing OWASP ZAP error 3
        #Disable permissions to unimportant stuff and only allow fullscreen=(self)
        response['Permissions-Policy'] = (
            "accelerometer=(), ambient-light-sensor=(), autoplay=(), "
            "battery=(), camera=(), display-capture=(), document-domain=(), "
            "encrypted-media=(), fullscreen=(self), geolocation=(), gyroscope=(), "
            "magnetometer=(), microphone=(), midi=(), payment=(), picture-in-picture=(), "
            "publickey-credentials-get=(), screen-wake-lock=(), usb=(), web-share=(), xr-spatial-tracking=()"
        )
        return response

# ZAP Ping