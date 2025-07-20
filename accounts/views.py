from django.shortcuts import render, redirect
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from django.urls import reverse
from django_ratelimit.decorators import ratelimit
from django_ratelimit.exceptions import Ratelimited
import pyotp
import qrcode
from io import BytesIO
import base64
from django.contrib.auth import login as django_login
from .forms import CustomUserCreationForm, CustomAuthenticationForm, EditProfileForm, TwoFactorForm
from .models import Role, User
from django.conf import settings
import requests
from django.contrib.sessions.models import Session


def secure_login(request, user):
    old_session_key = request.session.session_key
    request.session.flush()  # Generate new session
    django_login(request, user)

    request.session['fp_ip'] = request.META.get('REMOTE_ADDR')
    request.session['fp_ua'] = request.META.get('HTTP_USER_AGENT', '')

    # Kill the old session if it still exists
    if old_session_key:
        Session.objects.filter(session_key=old_session_key).delete()

def too_many_requests(request, exception: Ratelimited = None):
    """
    Renders the 429.html template when rate limit is exceeded.
    """
    return render(request, 'accounts/429.html', status=429)

def signup_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        
        recaptcha_response = request.POST.get('g-recaptcha-response') 
        
        # Verify reCAPTCHA
        payload = {
            'secret': settings.GOOGLE_RECAPTCHA_SECRET_KEY,
            'response': recaptcha_response,
        }
        r = requests.post(
            'https://www.google.com/recaptcha/api/siteverify',
            data=payload,
            timeout=10
        )
        result = r.json()
        if not result.get('success'):
            # If reCAPTCHA failed, return the form with errors
            messages.error(request, "Please complete the reCAPTCHA verification to proceed.")
            return render(request, 'accounts/signup.html', {'form': form})
            
        if form.is_valid():
            user = form.save(commit=False)
            patient_role = Role.objects.get(name='patient')
            user.role = patient_role
            user.save()
            secure_login(request, user)
            return redirect('dashboard')
    else:
        form = CustomUserCreationForm()
    return render(request, 'accounts/signup.html', {'form': form})

@ratelimit(key='ip', rate='5/m', method='POST', block=True)
def login_view(request):

    if request.method == 'POST' and getattr(request, 'limited', False):
        messages.error(request, "Too many login attempts—please wait 1 minute and try again.")
        form = CustomAuthenticationForm(request, data=request.POST or None)
        return render(request, "accounts/login.html", {"form": form})
    
    # Clear any leftover 2FA session data when accessing login page via GET
    if request.method == 'GET':
        request.session.pop('verify_2fa', None)
        request.session.pop('pre_2fa_user_id', None)
        
    # Check if we are in the 2FA verification step
    if request.method == 'POST' and 'verify_2fa' in request.session:
        user_id = request.session.get('pre_2fa_user_id')
        if user_id:
            try:
                user = User.objects.get(id=user_id)
                form = TwoFactorForm(request.POST, user=user)
                if form.is_valid():
                    # Clear the 2FA session data
                    del request.session['verify_2fa']
                    del request.session['pre_2fa_user_id']
                    
                    # Log the user in + rotate session key
                    secure_login(request, user)
                    messages.success(request, "Successfully logged in with 2FA!")
                    return redirect('dashboard')
                else:
                    return render(request, 'accounts/verify_2fa.html', {'form': form})
            except User.DoesNotExist:
                messages.error(request, "Session expired. Please log in again.")
                return redirect('login')
    
    # Bind the form up-front so it exists for both GET and POST
    form = CustomAuthenticationForm(request, data=request.POST or None)

    if request.method == "POST":
        # ----- reCAPTCHA block – disable for testing -----
        recaptcha_response = request.POST.get("g-recaptcha-response")
        payload = {
            "secret": settings.GOOGLE_RECAPTCHA_SECRET_KEY,
            "response": recaptcha_response,
        }
        r = requests.post(
            "https://www.google.com/recaptcha/api/siteverify",
            data=payload,
            timeout=10
        )
        result = r.json()
        if not result.get("success"):
            messages.error(request, "Please complete the reCAPTCHA verification to proceed.")
            return render(request, "accounts/login.html", {"form": form})
        # ----- end reCAPTCHA block ------------------------

        if form.is_valid():
            user = form.get_user()
            
            # Block IT admins from using regular login - they should use Django admin
            if user.is_superuser or (hasattr(user, 'role') and user.role and user.role.name == 'it_admin'):
                messages.error(request, "IT administrators must login through the admin interface.")
                messages.info(request, "Please use the Django admin login at /admin/")
                return render(request, "accounts/login.html", {"form": form})
        
            # Check if user has 2FA enabled
            if user.two_factor_enabled and user.totp_secret:
                # Store user ID in session for 2FA verification
                request.session['pre_2fa_user_id'] = str(user.id)
                request.session['verify_2fa'] = True
                
                # Redirect to 2FA verification
                two_fa_form = TwoFactorForm(user=user)
                return render(request, 'accounts/verify_2fa.html', {'form': two_fa_form})
            else:
                # No 2FA, log in directly
                secure_login(request, user)
    
                
                # Role-based redirects for regular users only
                if user.role.name == 'pharmacist':
                    return redirect('pharmacist:dashboard')
                else:  # patient
                    return redirect("dashboard")

    # For GET or for invalid POST fall through to here
    return render(request, "accounts/login.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect(f"{reverse('index')}?logged_out=1")

@login_required
def dashboard_view(request):
    # Block IT admins from accessing regular dashboard
    if request.user.is_superuser or (hasattr(request.user, 'role') and request.user.role and request.user.role.name == 'it_admin'):
        messages.info(request, "IT administrators should use the Django admin interface.")
        return redirect('/admin/')
    
    role = request.user.role.name if request.user.role else 'Unknown'

    # Role-based dashboard redirects for regular users
    if role == 'pharmacist':
        return redirect('pharmacist:dashboard')
    else:  # patient or unknown
        from prescriptions.models import RefillRequest
        from payments.models import Bill, Payment
        
        context = {
            'user': request.user,
            'role': role,
        }
        
        # Add refill statistics and recent activity
        if role == 'patient':
            # Get refill statistics
            user_refills = RefillRequest.objects.filter(patient=request.user)
            context.update({
                'total_refills_count': user_refills.count(),
                'pending_refills_count': user_refills.filter(status='pending').count(),
                'approved_refills_count': user_refills.filter(status='approved').count(),
                'recent_refills': user_refills.order_by('-created_at')[:5],
            })
            
            # Get billing information
            user_bills = Bill.objects.filter(patient=request.user)
            outstanding_bills = user_bills.filter(status='pending')
            context.update({
                'outstanding_bills_count': outstanding_bills.count(),
                'outstanding_bills': outstanding_bills,
                'total_bills_amount': sum(bill.total_amount for bill in outstanding_bills),
                'recent_payments': Payment.objects.filter(bill__patient=request.user).order_by('-created_at')[:5],
            })
            
            # Get orders with tracking statuses (preparing, shipped, delivered)
            orders_with_status = user_refills.filter(
                status__in=['preparing', 'shipped', 'delivered']
            ).order_by('-created_at')
            context['orders_with_status'] = orders_with_status
        
        return render(request, 'accounts/dashboard.html', context)

@login_required
def edit_profile_view(request):
    user = request.user
    if request.method == 'POST':
        # Handle 2FA enable/disable
        if 'toggle_2fa' in request.POST:
            if user.two_factor_enabled:
                # Disable 2FA
                user.two_factor_enabled = False
                user.totp_secret = None
                user.save()
                messages.success(request, "Two-Factor Authentication has been disabled.")
            else:
                # Enable 2FA
                secret = pyotp.random_base32()
                
                # Generate QR code
                provisioning_uri = pyotp.totp.TOTP(secret).provisioning_uri(
                    name=user.email,
                    issuer_name='MedSafe'
                )
                
                # Store QR code in session for display
                request.session['show_qr'] = True
                request.session['qr_uri'] = provisioning_uri
                request.session['qr_secret'] = secret
                
                messages.info(request, "Scan the QR code with Google Authenticator to complete setup.")
            
            return redirect('edit_profile')
        
        # Handle QR code confirmation
        elif 'confirm_2fa' in request.POST:
            token = request.POST.get('otp_token', '')
            secret = request.session.get('qr_secret', '')
            
            if secret and token:
                totp = pyotp.TOTP(secret)
                if totp.verify(token, valid_window=1):
                    # Now save the secret and enable 2FA
                    user.totp_secret = secret
                    user.two_factor_enabled = True
                    user.save()
                    
                    # Clear session data
                    request.session.pop('show_qr', None)
                    request.session.pop('qr_uri', None)
                    request.session.pop('qr_secret', None)
                    
                    messages.success(request, "Two-Factor Authentication has been successfully enabled!")
                else:
                    messages.error(request, "Invalid code. Please try again.")
            
            return redirect('edit_profile')
        
        # Handle cancel 2FA setup
        elif 'cancel_2fa' in request.POST:
            # Clear session data
            request.session.pop('show_qr', None)
            request.session.pop('qr_uri', None)
            request.session.pop('qr_secret', None)
            messages.info(request, "Two-Factor Authentication setup cancelled.")
            return redirect('edit_profile')
        
        # Regular profile update
        else:
            form = EditProfileForm(request.POST, instance=user, user=user)
            if form.is_valid():
                user = form.save()  # capture updated user instance
                if form.cleaned_data.get('new_password1'):
                    update_session_auth_hash(request, user)  # only update session if password changed
                messages.success(request, "Your profile has been updated successfully.")
                return redirect('dashboard')
            else:
                messages.error(request, "Please correct the errors below.")
    else:
        form = EditProfileForm(instance=user, user=user)
    
    # Check if we need to show QR code
    show_qr = request.session.get('show_qr', False)
    qr_uri = request.session.get('qr_uri', '')
    
    context = {
        'form': form,
        'show_qr': show_qr,
        'qr_uri': qr_uri,
        'two_factor_enabled': user.two_factor_enabled
    }
    
    return render(request, 'accounts/edit_profile.html', context)

@login_required
def generate_qr_code(request):
    """Generate QR code image for 2FA setup"""
    if request.user.totp_secret:
        secret = request.user.totp_secret
        provisioning_uri = pyotp.totp.TOTP(secret).provisioning_uri(
            name=request.user.email,
            issuer_name='MedSafe'
        )
        
        # Generate QR code
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(provisioning_uri)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Convert to base64
        buffer = BytesIO()
        img.save(buffer, format="PNG")
        img_str = base64.b64encode(buffer.getvalue()).decode()
        
        return HttpResponse(f'data:image/png;base64,{img_str}')
