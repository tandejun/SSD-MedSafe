from django import forms
from django.core.exceptions import ValidationError
from django.contrib.auth import password_validation
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from .models import User
import pyotp

# Custom form for user registration
class CustomUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'password1', 'password2')

class TwoFactorForm(forms.Form):
    otp_token = forms.CharField(
        max_length=6,
        min_length=6,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter 6-digit code',
            'autocomplete': 'off'
        })
    )

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

    def clean_otp_token(self):
        token = self.cleaned_data.get('otp_token')
        if not token.isdigit():
            raise ValidationError("Please enter only digits")
        
        if self.user and self.user.totp_secret:
            totp = pyotp.TOTP(self.user.totp_secret)
            if not totp.verify(token, valid_window=1):
                raise ValidationError("Invalid authentication code")
        
        return token

# Custom form for user login
class CustomAuthenticationForm(AuthenticationForm):
    class Meta:
        model = User # Custom user model in models.py
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Username' 
        })
        self.fields['password'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Password' 
        })
    
    # Just to check if the user still active or not and has a role or not
    def confirm_login_allowed(self, user):
        """
        Controls whether the given User may log in. This is a policy setting,
        independent of end-user authentication. This default behavior is to
        allow login by active users, and reject login by inactive users.
        
        Also prevents IT admins from using regular login form.
        """
        if not user.is_active:
            raise ValidationError(
                "This account is inactive.",
                code='inactive',
            )
        
        # Block IT admins from using regular login form
        if user.is_superuser or (hasattr(user, 'role') and user.role and user.role.name == 'it_admin'):
            raise ValidationError(
                "IT administrators must login through the Django admin interface at /admin/",
                code='admin_wrong_login',
            )
        
        # Check if user has a role
        if not hasattr(user, 'role') or not user.role:
            raise ValidationError(
                "This account does not have a valid role assigned.",
                code='no_role',
            )

# Custom form for user edit profile
class EditProfileForm(forms.ModelForm):
    current_password = forms.CharField(
        label='Current Password',
        widget=forms.PasswordInput,
        required=False,  # changed to False
    )
    new_password1 = forms.CharField(
        label='New Password',
        widget=forms.PasswordInput,
        required=False,
        help_text=password_validation.password_validators_help_text_html()
    )
    new_password2 = forms.CharField(
        label='Confirm New Password',
        widget=forms.PasswordInput,
        required=False,
    )

    class Meta:
        model = User
        fields = ['email', 'first_name', 'last_name']

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user')
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        new_password1 = cleaned_data.get('new_password1')
        new_password2 = cleaned_data.get('new_password2')
        current_password = cleaned_data.get('current_password')

        # If user wants to change password, current_password is required and must be valid
        if new_password1 or new_password2:
            if not current_password:
                self.add_error('current_password', "Please enter your current password to change your password.")
            elif not self.user.check_password(current_password):
                self.add_error('current_password', "Current password is incorrect.")

            if new_password1 != new_password2:
                self.add_error('new_password2', "The new passwords do not match.")
            else:
                # validate password strength (Django's default requirements)
                password_validation.validate_password(new_password1, self.user)

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        new_password = self.cleaned_data.get('new_password1')

        if new_password:
            user.set_password(new_password)

        if commit:
            user.save()
        return user