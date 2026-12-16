from django.core.exceptions import PermissionDenied
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponseRedirect
from django.urls import reverse

from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.auth.decorators import login_required

from .models import Ticket, TicketPriority, TicketStatus
from .queries import build_ticket_analytics, filter_tickets, get_user_tickets
from .forms import (
    TicketForm,
    SignUpForm,
    UsernameUpdateForm,
    PasswordUpdateForm,
    EmailUpdateForm,
    FirstNameUpdateForm,
    LastNameUpdateForm,
    TicketReplyForm,
)



def home(request):

    return render(request, 'home.html')

@login_required
def index(request):
    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', 'all').strip() or 'all'
    priority_filter = request.GET.get('priority', 'all').strip() or 'all'

    all_tickets = get_user_tickets(request.user)
    analytics = build_ticket_analytics(all_tickets)
    tickets = filter_tickets(
        all_tickets,
        query=query,
        status=status_filter,
        priority=priority_filter,
        user=request.user,
    )

    context = {
        'tickets': tickets,
        'analytics': analytics,
        'query': query,
        'status_filter': status_filter,
        'priority_filter': priority_filter,
        'status_choices': TicketStatus.values,
        'priority_choices': TicketPriority.values,
        'has_active_filters': bool(
            query or status_filter.lower() != 'all' or priority_filter.lower() != 'all'
        ),
    }
    return render(request, 'index.html', context)


@login_required
def ticketView(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)
    if ticket.created_by_id != request.user.id and not request.user.is_staff:
        raise PermissionDenied("You do not have permission to access this ticket.")

    replies = ticket.get_replies()

    if request.method == 'POST':
        if 'priority' in request.POST and (ticket.created_by == request.user or request.user.is_staff):
            new_priority = request.POST.get('priority', '').strip()
            if new_priority in TicketPriority.values:
                ticket.priority = new_priority
                ticket.save()
            return redirect('ticketsapp:ticketView', ticket_id=ticket_id)

        form = TicketReplyForm(request.POST)
        if form.is_valid():
            reply = form.save(commit=False)
            reply.ticket = ticket
            reply.user = request.user
            reply.save()

            return redirect('ticketsapp:ticketView', ticket_id=ticket_id)
    else:
        form = TicketReplyForm()
    return render(
        request,
        'ticketView.html',
        {
            'ticket': ticket,
            'form': form,
            'replies': replies,
            'priority_choices': TicketPriority.values,
        },
    )



@login_required
def create_ticket(request):
    if request.method == 'POST':
        form = TicketForm(request.POST)
        if form.is_valid():
            ticket = form.save(commit=False)
            ticket.save(user=request.user)
            return HttpResponseRedirect(reverse('ticketsapp:ticketView', args=(ticket.id,)))
    else:
        form = TicketForm()
    return render(request, 'create_ticket.html', {'form': form})

class LoginView(LoginView):
    template_name = 'registration/login.html'

class LogoutView(LogoutView):
    template_name = 'registration/logout.html'

def signup(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = SignUpForm()
    return render(request, 'signup.html', {'form':form})

@login_required
def account_details_view(request):
    user = request.user
    return render(request, 'edit_acc/account_details.html', {'user': user})

@login_required
def username_update_view(request):
    if request.method == 'POST':
        form = UsernameUpdateForm(request.POST)
        if form.is_valid():
            new_username = form.cleaned_data['new_username']
            user = request.user
            user.username = new_username
            user.save()
            return redirect('ticketsapp:account_details')
    else:
        form = UsernameUpdateForm()
    
    return render(request, 'edit_acc/username_update.html', {'form': form})

@login_required
def password_update_view(request):
    if request.method == 'POST':
        form = PasswordUpdateForm(request.POST)
        if form.is_valid():
            current_password = form.cleaned_data['current_password']
            new_password = form.cleaned_data['new_password']
            confirm_password = form.cleaned_data['confirm_password']
            user = request.user
            if user.check_password(current_password) and new_password == confirm_password:
                user.set_password(new_password)
                user.save()
                update_session_auth_hash(request, user)  # Update session with new password
                return redirect('ticketsapp:account_details')
            else:
                form.add_error('confirm_password', 'Passwords do not match.')
    else:
        form = PasswordUpdateForm()
    
    return render(request, 'edit_acc/password_update.html', {'form': form})

@login_required
def email_update_view(request):
    if request.method == 'POST':
        form = EmailUpdateForm(request.POST)
        if form.is_valid():
            new_email = form.cleaned_data['new_email']
            user = request.user
            user.email = new_email
            user.save()
            return redirect('ticketsapp:account_details')
    else:
        form = EmailUpdateForm(initial={'new_email': request.user.email})
    
    return render(request, 'edit_acc/email_update.html', {'form': form})

@login_required
def first_name_update_view(request):
    if request.method == 'POST':
        form = FirstNameUpdateForm(request.POST)
        if form.is_valid():
            new_first_name = form.cleaned_data['new_first_name']
            user = request.user
            user.first_name = new_first_name
            user.save()
            return redirect('ticketsapp:account_details')
    else:
        form = FirstNameUpdateForm(initial={'new_first_name': request.user.first_name})
    
    return render(request, 'edit_acc/first_name_update.html', {'form': form})

@login_required
def last_name_update_view(request):
    if request.method == 'POST':
        form = LastNameUpdateForm(request.POST)
        if form.is_valid():
            new_last_name = form.cleaned_data['new_last_name']
            user = request.user
            user.last_name = new_last_name
            user.save()
            return redirect('ticketsapp:account_details')
    else:
        form = LastNameUpdateForm(initial={'new_last_name': request.user.last_name})
    
    return render(request, 'edit_acc/last_name_update.html', {'form': form})

