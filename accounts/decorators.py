from functools import wraps
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.contrib import messages

"""
Role-based access control decorators for MedSafe

STRICT LOGIN SEPARATION:
- Regular Users (patients, pharmacists): Login via /accounts/login/
- IT Admins: Login ONLY via Django admin interface /admin/login/

IMPORTANT: IT admins are BLOCKED from using the regular login form
and can only access the system through Django admin interface.

Usage:
- @patient_required - for patient-only views
- @pharmacist_required - for pharmacist-only views  
- @admin_required - for IT admin views (uses Django admin login only)
"""

def role_required(role_name):
    """
    Decorator that requires a specific role to access a view.
    Usage: @role_required('pharmacist')
    """
    def decorator(view_func):
        @wraps(view_func)
        @login_required(login_url='/accounts/login/')  # Regular user login
        def _wrapped_view(request, *args, **kwargs):
            if not hasattr(request.user, 'role') or not request.user.role:
                messages.error(request, "You don't have permission to access this page.")
                return redirect('dashboard')
            
            if request.user.role.name != role_name:
                messages.error(request, f"You need {role_name} privileges to access this page.")
                return redirect('dashboard')
            
            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator

# Pharmacist role decorators
def pharmacist_required(view_func):
    """
    Decorator that requires pharmacist role.
    Usage: @pharmacist_required
    """
    return role_required('pharmacist')(view_func)

# Admin role decorators
def admin_required(view_func):
    """
    Decorator that requires it_admin role and superuser status.
    IT admins should login through Django admin interface.
    Usage: @admin_required
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        # Check if user is logged in
        if not request.user.is_authenticated:
            messages.error(request, "You need to login as an admin to access this page.")
            return redirect('/admin/login/')
        
        # Check if user is superuser (IT admin is a superuser)
        if not request.user.is_superuser:
            messages.error(request, "You need IT admin privileges to access this page.")
            return redirect('/admin/')
        
        # Dual validation check
        if hasattr(request.user, 'role') and request.user.role and request.user.role.name != 'it_admin':
            messages.error(request, "You need IT admin role to access this page.")
            return redirect('/admin/')
            
        return view_func(request, *args, **kwargs)
    return _wrapped_view

# Patient role decorators
def patient_required(view_func):
    """
    Decorator that requires patient role.
    Usage: @patient_required
    """
    return role_required('patient')(view_func)
