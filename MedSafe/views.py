from django.shortcuts import render
from django.contrib import messages

def index(request):
    if request.GET.get('logged_out') == '1':
        messages.success(request, "You have successfully logged out.")
    return render(request, 'index.html')