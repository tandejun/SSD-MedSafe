from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.conf import settings
from datetime import timedelta
from decimal import Decimal
import json
import stripe

from .models import Payment, Bill

# Set Stripe API key
stripe.api_key = settings.STRIPE_SECRET_KEY

@login_required
def outstanding_bills(request):
    """View all outstanding bills for the patient"""
    bills = Bill.objects.filter(
        patient=request.user, 
        status='pending'
    ).order_by('-issue_date')
    
    # Calculate total amount
    total_amount = sum(bill.total_amount for bill in bills) if bills else 0
    
    context = {
        'bills': bills,
        'total_amount': total_amount,
    }
    return render(request, 'payments/outstanding_bills.html', context)

@login_required
def bill_detail(request, bill_id):
    """View detailed bill information"""
    bill = get_object_or_404(Bill, id=bill_id, patient=request.user)
    
    context = {
        'bill': bill,
    }
    return render(request, 'payments/bill_detail.html', context)

@login_required
def create_payment(request, bill_id):
    """Create a payment for a bill"""
    try:
        bill = get_object_or_404(Bill, id=bill_id, patient=request.user)
        
        # Check if bill is pending payment
        if bill.status != 'pending':
            messages.error(request, "This bill has already been processed.")
            return redirect('dashboard')
        
        # Check if payment already exists
        existing_payment = Payment.objects.filter(bill=bill).first()
        if existing_payment:
            if existing_payment.status == 'completed':
                messages.info(request, "This bill has already been paid.")
                return redirect('dashboard')
            elif existing_payment.status == 'pending':
                # Check if the pending payment is recent (within last 30 minutes)
                if existing_payment.created_at > timezone.now() - timedelta(minutes=30):
                    # Delete the old pending payment to allow a new one
                    existing_payment.delete()
                else:
                    existing_payment.delete()
        
        if request.method == 'POST':
            try:
                # Get description - handle case where refill_request might not exist
                try:
                    description = f'Payment for refill request #{bill.refill_request.id}'
                except:
                    description = f'Payment for medical bill {bill.bill_number}'
                
                # Create Stripe Checkout Session
                checkout_session = stripe.checkout.Session.create(
                    payment_method_types=['card'],
                    line_items=[{
                        'price_data': {
                            'currency': 'usd',
                            'product_data': {
                                'name': f'Medical Bill {bill.bill_number}',
                                'description': description,
                            },
                            'unit_amount': int(bill.total_amount * 100),  # Stripe uses cents
                        },
                        'quantity': 1,
                    }],
                    mode='payment',
                    success_url=request.build_absolute_uri(f'/payments/success/{bill.id}/'),
                    cancel_url=request.build_absolute_uri(f'/payments/bill/{bill.id}/'),
                    metadata={
                        'bill_id': bill.id,
                        'patient_id': request.user.id,
                    }
                )
                
                # Create payment record with pending status
                payment = Payment.objects.create(
                    patient=request.user,
                    bill=bill,
                    amount=bill.total_amount,
                    currency='USD',
                    status='pending',
                    stripe_payment_intent_id=checkout_session.payment_intent
                )
                
                # Return HTML page with redirect to Stripe
                response_html = f'''
                <html>
                <head>
                    <meta http-equiv="refresh" content="0;url={checkout_session.url}">
                    <title>Redirecting to Payment</title>
                </head>
                <body>
                    <p>Redirecting to Stripe payment page...</p>
                    <p>If you are not redirected automatically, <a href="{checkout_session.url}">click here</a>.</p>
                    <script>window.location.href = "{checkout_session.url}";</script>
                </body>
                </html>
                '''
                return HttpResponse(response_html)
                
            except stripe.error.StripeError as e:
                messages.error(request, f"Payment processing error: {str(e)}")
                return redirect('payments:bill_detail', bill_id=bill.id)
        
        context = {
            'bill': bill,
            'total_amount': bill.total_amount,
            'debug': settings.DEBUG,
        }
        return render(request, 'payments/payment_page.html', context)
        
    except Exception as e:
        messages.error(request, f"Error creating payment: {str(e)}")
        return redirect('dashboard')

@login_required
@require_POST
def process_payment(request, payment_id):
    """Process the payment (simplified version without Stripe)"""
    try:
        payment = get_object_or_404(Payment, id=payment_id, patient=request.user)
        
        # For now, just mark as completed (in real implementation, this would integrate with Stripe)
        payment.status = 'completed'
        payment.save()
        
        # Update bill status
        if payment.bill:
            payment.bill.status = 'paid'
            payment.bill.paid_date = timezone.now()
            payment.bill.save()
        
        messages.success(request, f"Payment of ${payment.amount} completed successfully!")
        return redirect('payments:payment_success', payment_id=payment.id)
        
    except Exception as e:
        messages.error(request, f"Payment failed: {str(e)}")
        return redirect('payments:payment_cancelled', payment_id=payment.id)

def payment_success(request, bill_id):
    """Robust single bill payment success page, works after Stripe redirect even if webhook timing or session is lost."""
    try:
        bill = Bill.objects.get(id=bill_id)
    except Bill.DoesNotExist:
        # Fallback: try to find a recently paid bill
        bill = Bill.objects.filter(
            id=bill_id,
            status='paid',
            paid_date__gte=timezone.now() - timedelta(minutes=30)
        ).first()
        if not bill:
            messages.error(request, "Bill not found or not paid. Please contact support if you have been charged.")
            return redirect('dashboard')

    # Mark as paid if still pending (in case webhook hasn't run yet)
    if bill.status == 'pending':
        bill.status = 'paid'
        bill.paid_date = timezone.now()
        bill.save()
        if hasattr(bill, 'refill_request') and bill.refill_request and bill.refill_request.status == 'approved':
            bill.refill_request.status = 'preparing'
            bill.refill_request.save()
        payment = Payment.objects.filter(bill=bill, status='pending').first()
        if payment:
            payment.status = 'completed'
            payment.save()
    # If already paid, just show the page
    return render(request, 'payments/payment_success.html', {'bill': bill})

@login_required
def payment_cancelled(request, payment_id=None):
    """Payment cancelled page"""
    if payment_id:
        payment = get_object_or_404(Payment, id=payment_id, patient=request.user)
        context = {'payment': payment}
    else:
        context = {}
    return render(request, 'payments/payment_cancelled.html', context)

@csrf_exempt
def stripe_webhook(request):
    """Handle Stripe webhooks"""
    payload = request.body
    sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
    
    try:
        if settings.STRIPE_WEBHOOK_SECRET:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
        else:
            # For development/testing without webhook secret
            event = json.loads(payload)
            
    except ValueError:
        # Invalid payload
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError:
        # Invalid signature
        return HttpResponse(status=400)

    # Handle the checkout.session.completed event
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        
        # Retrieve the bill and payment
        bill_id = session['metadata']['bill_id']
        try:
            bill = Bill.objects.get(id=bill_id)
            payment = Payment.objects.get(bill=bill, status='pending')
            
            # Update payment status
            payment.status = 'completed'
            payment.stripe_payment_intent_id = session.get('payment_intent')
            payment.save()
            
            # Update bill status
            bill.status = 'paid'
            bill.paid_date = timezone.now()
            bill.save()
            
        except (Bill.DoesNotExist, Payment.DoesNotExist):
            return HttpResponse(status=400)
    
    return HttpResponse(status=200)

# Legacy view for old refill-based payments (for backward compatibility)
@login_required
def create_payment_legacy(request, refill_id):
    """Create a payment for a refill request (legacy support)"""
    try:
        from prescriptions.models import RefillRequest
        refill_request = get_object_or_404(RefillRequest, id=refill_id, patient=request.user)
        
        # Check if bill exists for this refill
        if hasattr(refill_request, 'bill') and refill_request.bill:
            return redirect('payments:create_payment', bill_id=refill_request.bill.id)
        
        messages.error(request, "No bill found for this refill request.")
        return redirect('dashboard')
        
    except Exception as e:
        messages.error(request, f"Error: {str(e)}")
        return redirect('dashboard')
        for item in refill_request.items.all():
            medication = item.prescription_item.medication
            
            # Calculate daily doses based on frequency
            daily_doses = parse_frequency(item.prescription_item.frequency)
            total_units = item.requested_days * daily_doses
            
            # Check if medication has a unit price
            if hasattr(medication, 'unit_price') and medication.unit_price:
                item_cost = medication.unit_price * total_units
                total_cost += item_cost
            else:
                # Default cost if no unit price is set
                item_cost = Decimal('10.00') * total_units  # $10 per unit as default
                total_cost += item_cost
                
        return total_cost
    except Exception:
        return None

def parse_frequency(frequency_text):
    """Parse frequency text to determine daily doses"""
    if not frequency_text:
        return 1
        
    frequency = frequency_text.lower().strip()
        
    # Check for specific number patterns first
    if any(phrase in frequency for phrase in ['three times', '3 times', '3x', 'thrice']):
        return 3
    elif any(phrase in frequency for phrase in ['four times', '4 times', '4x']):
        return 4
    elif any(phrase in frequency for phrase in ['five times', '5 times', '5x']):
        return 5
    elif any(phrase in frequency for phrase in ['six times', '6 times', '6x']):
        return 6
    elif any(phrase in frequency for phrase in ['twice', '2 times', '2x', 'two times']):
        return 2
    elif any(phrase in frequency for phrase in ['once', '1 time', '1x']) or (frequency == 'daily'):
        return 1
        
    # Number extraction as fallback
    import re
    numbers = re.findall(r'\b(\d+)\b', frequency)
    if numbers:
        try:
            return min(int(numbers[0]), 6)  # Cap at 6 times daily for safety
        except ValueError:
            pass
            
    return 1  # Default to once daily

@login_required
def create_payment_all(request):
    """Create a payment for all outstanding bills"""
    try:
        # Get all pending bills for the user
        bills = Bill.objects.filter(
            patient=request.user, 
            status='pending'
        ).order_by('-issue_date')
        
        if not bills.exists():
            messages.info(request, "You have no outstanding bills to pay.")
            return redirect('dashboard')
        
        # Calculate total amount
        total_amount = sum(bill.total_amount for bill in bills)
        
        if request.method == 'POST':
            try:
                # Create line items for each bill
                line_items = []
                for bill in bills:
                    # Get description - handle case where refill_request might not exist
                    try:
                        description = f'Payment for refill request #{bill.refill_request.id}'
                    except:
                        description = f'Payment for medical bill {bill.bill_number}'
                    
                    line_items.append({
                        'price_data': {
                            'currency': 'usd',
                            'product_data': {
                                'name': f'Medical Bill {bill.bill_number}',
                                'description': description,
                            },
                            'unit_amount': int(bill.total_amount * 100),  # Stripe uses cents
                        },
                        'quantity': 1,
                    })
                
                # Create Stripe Checkout Session
                checkout_session = stripe.checkout.Session.create(
                    payment_method_types=['card'],
                    line_items=line_items,
                    mode='payment',
                    success_url=request.build_absolute_uri(f'/payments/success-all/?bill_ids={",".join(str(bill.id) for bill in bills)}'),
                    cancel_url=request.build_absolute_uri('/payments/bills/'),
                    metadata={
                        'bill_ids': ','.join(str(bill.id) for bill in bills),
                        'patient_id': request.user.id,
                        'total_bills': bills.count(),
                    }
                )
                
                # Create payment records for each bill with pending status
                for bill in bills:
                    # Check if payment already exists for this bill
                    if not (hasattr(bill, 'payment') and bill.payment and bill.payment.status in ['completed', 'pending']):
                        payment = Payment.objects.create(
                            patient=request.user,
                            bill=bill,
                            amount=bill.total_amount,
                            currency='USD',
                            status='pending',
                            stripe_payment_intent_id=checkout_session.payment_intent
                        )
                
                # Return HTML page with redirect to Stripe
                response_html = f'''
                <html>
                <head>
                    <meta http-equiv="refresh" content="0;url={checkout_session.url}">
                    <title>Redirecting to Payment</title>
                </head>
                <body>
                    <p>Redirecting to Stripe payment page...</p>
                    <p>If you are not redirected automatically, <a href="{checkout_session.url}">click here</a>.</p>
                    <script>window.location.href = "{checkout_session.url}";</script>
                </body>
                </html>
                '''
                return HttpResponse(response_html)
                
            except stripe.error.StripeError as e:
                messages.error(request, f"Payment processing error: {str(e)}")
                return redirect('payments:outstanding_bills')
            except Exception as e:
                messages.error(request, f"Error creating payment: {str(e)}")
                return redirect('payments:outstanding_bills')
        
        context = {
            'bills': bills,
            'total_amount': total_amount,
            'bills_count': bills.count(),
            'debug': settings.DEBUG,
        }
        return render(request, 'payments/payment_all_page.html', context)
        
    except Exception as e:
        messages.error(request, f"Error creating payment: {str(e)}")
        return redirect('dashboard')

def payment_success_all(request):
    """Payment success page for all bills - matches single bill behavior"""
    try:
        # Get session_id from Stripe callback or find recent bills
        session_id = request.GET.get('session_id')
        bill_ids_param = request.GET.get('bill_ids')
        
        bills_to_pay = []
        
        # Try to get bills from metadata first
        if bill_ids_param:
            try:
                bill_ids = [int(id.strip()) for id in bill_ids_param.split(',')]
                bills_to_pay = Bill.objects.filter(id__in=bill_ids)
            except ValueError:
                 bills_to_pay = []
        
        # Fallback: find recent pending bills
        if not bills_to_pay:
            # If user is authenticated, get their pending bills
            if request.user.is_authenticated:
                bills_to_pay = Bill.objects.filter(
                    patient=request.user, 
                    status='pending',
                    created_at__gte=timezone.now() - timedelta(hours=2)  # Recent bills
                )
            else:
                # If not authenticated, try to find bills that were just paid
                bills_to_pay = Bill.objects.filter(
                    status='pending',
                    updated_at__gte=timezone.now() - timedelta(minutes=30)
                )
        
        # Mark bills as paid
        bills_just_paid = []
        for bill in bills_to_pay:
            if bill.status == 'pending':
                bill.status = 'paid'
                bill.paid_date = timezone.now()
                bill.save()
                bills_just_paid.append(bill)
                
                # Update refill request status to preparing after payment
                if hasattr(bill, 'refill_request') and bill.refill_request:
                    refill = bill.refill_request
                    if refill.status == 'approved':
                        refill.status = 'preparing'
                        refill.save()
                
                # Also update payment records
                try:
                    payment = Payment.objects.get(bill=bill, status='pending')
                    payment.status = 'completed'
                    payment.save()
                except Payment.DoesNotExist:
                    pass
        
        # Calculate total for bills just paid
        total_paid = sum(bill.total_amount for bill in bills_just_paid)
        
        context = {
            'bills': bills_just_paid,
            'total_paid': total_paid,
            'bills_count': len(bills_just_paid),
        }
        return render(request, 'payments/payment_success_all.html', context)
        
    except Exception as e:
        # Fallback: show generic success and redirect to bills
        messages.success(request, "Payment completed successfully!")
        return redirect('payments:outstanding_bills')

@login_required
def debug_stripe_redirect(request):
    """Debug view to test Stripe redirect (DEBUG mode only)"""
    if not settings.DEBUG:
        return HttpResponse("This view is only available in DEBUG mode", status=403)
    
    # Get the stored checkout URL from session
    checkout_url = request.session.get('stripe_checkout_url')
    
    if checkout_url:
        context = {
            'checkout_url': checkout_url,
            'message': 'Stripe checkout URL found in session'
        }
    else:
        context = {
            'message': 'No Stripe checkout URL found in session'
        }
    
    return render(request, 'payments/debug_redirect.html', context)
