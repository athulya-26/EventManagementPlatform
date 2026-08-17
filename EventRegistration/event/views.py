from django.utils import timezone
from datetime import datetime
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from datetime import date, timedelta
from django.contrib.auth import update_session_auth_hash # NEW
from .models import Category, Event, Registration, Wishlist, Notification, UserProfile # Added UserProfile
from django.contrib.auth import update_session_auth_hash, logout
from django.contrib.auth import logout
from django.shortcuts import redirect
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.hashers import make_password
from django.shortcuts import render, redirect, get_object_or_404


# --- NEW HELPER FUNCTION ---
def get_profile_pic(user):
    try:
        if user.userprofile.profile_picture:
            return user.userprofile.profile_picture.url
    except:
        pass
    return None

def generate_date_notifications(user_email):
    
    from django.contrib.auth.models import User
    try:
        user = User.objects.get(email=user_email)
        if hasattr(user, 'userprofile') and not user.userprofile.email_notifications:
            return  # Exit instantly and do not generate notifications if toggle is OFF
    except User.DoesNotExist:
        pass

    if not user_email:
        return
        
    today = date.today()
    tomorrow = today + timedelta(days=1)
    
    # Find all active events this user is registered for
    user_regs = Registration.objects.filter(email=user_email, event__status__iexact='Active')
    
    for reg in user_regs:
        event = reg.event
        if event.start_date:
            if event.start_date == tomorrow:
                msg = f"Reminder: The event '{event.name}' is happening tomorrow!"
                # Prevent creating the same notification twice
                if not Notification.objects.filter(user_email=user_email, message=msg).exists():
                    Notification.objects.create(user_email=user_email, message=msg)
                    
            elif event.start_date == today:
                msg = f"Reminder: The event '{event.name}' is happening today!"
                if not Notification.objects.filter(user_email=user_email, message=msg).exists():
                    Notification.objects.create(user_email=user_email, message=msg)


# --- NEW VIEW: Mark as Read ---
@login_required(login_url='/')
def mark_notification_read(request, notif_id):
    try:
        # Find the notification and mark it read
        notif = Notification.objects.get(id=notif_id, user_email=request.user.email)
        notif.is_read = True
        notif.save()
    except Notification.DoesNotExist:
        pass
    
    # Redirect the user back to whatever page they were just on
    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))


# --- EXISTING VIEWS (Updated to hide read notifications) ---
login_required(login_url='/')
def dashboard(request):
    if not request.user.is_staff:
        return redirect('participant_dashboard')
    generate_date_notifications(request.user.email)
    user_notifications = Notification.objects.filter(user_email=request.user.email, is_read=False).order_by('-created_at')
    
    context = {
        'category_count': Category.objects.count(),
        'total_events': Event.objects.count(),
        'total_registrations': Registration.objects.count(),
        'recent_events': Event.objects.select_related('category').order_by('-id')[:5],
        'notifications': user_notifications,
        'unread_count': user_notifications.count(),
        'profile_pic': get_profile_pic(request.user), # Pass profile pic
    }
    return render(request, 'admin.html', context)


@login_required(login_url='/')
def template_page(request, page):
    # Pages only admins can see
    admin_pages = [
        'create-event', 'event-list', 'complete-event-list', 
        'qr-scanner', 'create-category', 'category-list', 
        'add-event-member', 'join-event-list'
    ]
    
    # Pages participants can see
    participant_pages = [
        'available-events', 'my-wishlist', 
        'edit-profile', 'view-profile'
    ]
    
    # Security Check: Kick non-admins out of admin pages
    if page in admin_pages and not request.user.is_staff:
        return redirect('participant_dashboard')
        
    allowed_pages = admin_pages + participant_pages
    if page not in allowed_pages:
        raise Http404
        
    # ... inside template_page function ...
    
    template_name = f"{page}.html"
    
    today = timezone.now().date()
    
    # 1. Automatically mark past events as Completed
    Event.objects.filter(end_date__lt=today).exclude(status__iexact='completed').update(status='Completed')

    # 2. NEW: Automatically delete all wishlists tied to completed events
    Wishlist.objects.filter(event__status__iexact='completed').delete()
    
    # 3. NEW: Automatically delete all registrations tied to completed events
    Registration.objects.filter(event__status__iexact='completed').delete()

    generate_date_notifications(request.user.email)
    user_notifications = Notification.objects.filter(user_email=request.user.email, is_read=False).order_by('-created_at')
    
    base_context = {
        'notifications': user_notifications, 
        'unread_count': user_notifications.count(),
        'profile_pic': get_profile_pic(request.user) 
    }

    # ---------------- VIEW PROFILE ---------------- #
    if template_name == 'view-profile.html':
        # Ensure the profile exists before viewing
        UserProfile.objects.get_or_create(user=request.user)
        return render(request, template_name, base_context)

    # ---------------- EDIT PROFILE ---------------- #
    elif template_name == 'edit-profile.html':
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        context = {**base_context, 'error_msg': None, 'success_msg': None}

        if request.method == 'POST':
            # 1. Update Core Identity Fields
            display_name = request.POST.get('display_name', '').strip()
            email = request.POST.get('email', '').strip()
            
            if display_name:
                request.user.first_name = display_name
            if email:
                request.user.email = email
            request.user.save()

            # 2. Update Professional Profile Fields
            if 'profile_picture' in request.FILES:
                profile.profile_picture = request.FILES['profile_picture']
                context['profile_pic'] = profile.profile_picture.url 
                
            profile.job_title = request.POST.get('job_title', '')
            profile.phone_number = request.POST.get('phone_number', '')
            profile.timezone = request.POST.get('timezone', 'Asia/Kolkata')
            profile.email_notifications = request.POST.get('email_notifications') == 'on'
            profile.save()

            # 3. Handle Security / Password Change
            current_pass = request.POST.get('current_password')
            new_pass = request.POST.get('new_password')
            confirm_pass = request.POST.get('confirm_password')

            if current_pass or new_pass or confirm_pass:
                if not request.user.check_password(current_pass):
                    context['error_msg'] = "Current password is incorrect."
                elif new_pass != confirm_pass:
                    context['error_msg'] = "New passwords do not match."
                elif current_pass == new_pass:
                    context['error_msg'] = "The new password cannot be the same as your current password."
                else:
                    request.user.set_password(new_pass)
                    request.user.save()
                    logout(request)
                    return redirect('login')
            else:
                # Instantly redirect to the View Profile page after a successful update
                return redirect('dashboard_page', page='view-profile')

    # ---------------- CATEGORIES ---------------- #
    # ---------------- CATEGORIES ---------------- #
    if template_name == 'create-category.html':
        if request.method == 'POST':
            name = request.POST.get('name', '').strip()
            
            # NEW: Prevent Duplicate Categories
            if Category.objects.filter(name__iexact=name).exists():
                context = {**base_context, 'error_msg': f"A category named '{name}' already exists."}
                return render(request, template_name, context)
                
            Category.objects.create(
                name=name,
                description=request.POST.get('description', '').strip(),
                status=request.POST.get('status', 'active').strip()
            )
            return redirect('dashboard_page', page='category-list')
        return render(request, template_name, base_context)

    elif template_name == 'category-list.html':
        if request.method == 'POST':
            action = request.POST.get('action')
            item_id = request.POST.get('item_id')
            if action == 'delete':
                Category.objects.filter(id=item_id).delete()
            elif action == 'edit':
                category = Category.objects.get(id=item_id)
                category.description = request.POST.get('description', category.description)
                category.status = request.POST.get('status', category.status)
                category.save()
            return redirect('dashboard_page', page='category-list')
            
        context = {**base_context, 'categories': Category.objects.all()}
        return render(request, template_name, context)

    elif template_name == 'event-category-delete.html':
        if request.method == 'POST':
            Category.objects.filter(id=request.POST.get('category_id')).delete()
            return redirect('dashboard_page', page='category-list')
        context = {**base_context, 'categories': Category.objects.all()}
        return render(request, template_name, context)

    # ---------------- EVENTS ---------------- #
    elif template_name == 'create-event.html':
        if request.method == 'POST':
            name = request.POST.get('name', '').strip()
            category_id = request.POST.get('category')
            venue = request.POST.get('venue')
            start_date = request.POST.get('start_date')
            end_date = request.POST.get('end_date')
            status = request.POST.get('status')
            
            # NEW: Prevent Duplicate Events
            if Event.objects.filter(name__iexact=name).exists():
                base_context['error_msg'] = f"An event named '{name}' already exists."
                base_context['categories'] = Category.objects.all()
                base_context['today'] = today.strftime('%Y-%m-%d')
                return render(request, template_name, base_context)
            
            # Backend Validation: Prevent past events UNLESS status is 'Completed'
            start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
            if start_date_obj < today and status.lower() != 'completed':
                base_context['error_msg'] = "You can only create past events if their status is set to 'Completed'."
                base_context['categories'] = Category.objects.all()
                base_context['today'] = today.strftime('%Y-%m-%d')
                return render(request, template_name, base_context)

            allocated_budget = request.POST.get('allocated_budget') or 0.00
            actual_expenses = request.POST.get('actual_expenses') or 0.00
            sponsorship_revenue = request.POST.get('sponsorship_revenue') or 0.00

            category = Category.objects.get(id=category_id)

            Event.objects.create(
                name=name, category=category, venue=venue,
                start_date=start_date, end_date=end_date, status=status,
                allocated_budget=allocated_budget, actual_expenses=actual_expenses,
                sponsorship_revenue=sponsorship_revenue
            )
            return redirect('dashboard_page', page='event-list')

        base_context['categories'] = Category.objects.all()
        base_context['today'] = today.strftime('%Y-%m-%d')

    elif template_name == 'event-list.html':
        from django.db.models import Count  # <-- NEW: Import the counting tool

        if request.method == 'POST':
            action = request.POST.get('action')
            item_id = request.POST.get('item_id')
            
            if action == 'delete':
                try:
                    event_to_delete = Event.objects.get(id=item_id)
                    event_name = event_to_delete.name
                    event_date = event_to_delete.start_date
                    
                    if hasattr(request.user, 'userprofile') and request.user.userprofile.email_notifications:
                        affected_members = Registration.objects.filter(event=event_to_delete)
                        for member in affected_members:
                            Notification.objects.create(
                                user_email=member.email,
                                message=f"Alert: The event '{event_name}' scheduled for {event_date} has been canceled."
                            )
                    
                    event_to_delete.delete()
                except Event.DoesNotExist:
                    pass
                    
            elif action == 'edit':
                try:
                    event_to_edit = Event.objects.get(id=item_id)
                    event_to_edit.venue = request.POST.get('venue', event_to_edit.venue)
                    event_to_edit.status = request.POST.get('status', event_to_edit.status)
                    event_to_edit.save()
                except Event.DoesNotExist:
                    pass
                    
            return redirect('dashboard_page', page='event-list')
            
        # --- NEW: Annotate the query to count the registrations attached to each event ---
        active_events = Event.objects.exclude(status__iexact='completed')\
                                     .select_related('category')\
                                     .annotate(participant_count=Count('registration'))\
                                     .order_by('start_date')
                                     
        context = {**base_context, 'events': active_events}
        return render(request, template_name, context)

    elif template_name == 'event-list.html':
        if request.method == 'POST':
            action = request.POST.get('action')
            item_id = request.POST.get('item_id')
            
            if action == 'delete':
                try:
                    event_to_delete = Event.objects.get(id=item_id)
                    event_name = event_to_delete.name
                    event_date = event_to_delete.start_date
                    
                    if hasattr(request.user, 'userprofile') and request.user.userprofile.email_notifications:
                        affected_members = Registration.objects.filter(event=event_to_delete)
                        for member in affected_members:
                            Notification.objects.create(
                                user_email=member.email,
                                message=f"Alert: The event '{event_name}' scheduled for {event_date} has been canceled."
                            )
                    
                    event_to_delete.delete()
                except Event.DoesNotExist:
                    pass
                    
            elif action == 'edit':
                try:
                    event_to_edit = Event.objects.get(id=item_id)
                    event_to_edit.venue = request.POST.get('venue', event_to_edit.venue)
                    event_to_edit.status = request.POST.get('status', event_to_edit.status)
                    event_to_edit.save()
                except Event.DoesNotExist:
                    pass
                    
            return redirect('dashboard_page', page='event-list')
            
        # 1. Fetch the events and LOCK THEM IN MEMORY using list()
        # --- THE BULLETPROOF METHOD ---
        active_events = Event.objects.exclude(status__iexact='completed').select_related('category').order_by('start_date')
        
        # Calculate the highest wishlist count for the "Most Liked" badge
        max_wishlist_count = 0
        if active_events:
            max_wishlist_count = max(event.get_wishlist_count() for event in active_events)
                                     
        context = {
            **base_context, 
            'events': active_events,
            'max_wishlist_count': max_wishlist_count
        }
        return render(request, template_name, context)

    elif template_name == 'complete-event-list.html':
        completed = Event.objects.filter(status__iexact='completed').select_related('category').order_by('-end_date')
        context = {**base_context, 'completed_events': completed}
        return render(request, template_name, context)

    elif template_name == 'delete-event.html':
        if request.method == 'POST':
            event_to_delete = Event.objects.get(id=request.POST.get('event_id'))
            
            # Deletion notifications for members
            affected_members = Registration.objects.filter(event=event_to_delete)
            for member in affected_members:
                Notification.objects.create(
                    user_email=member.email,
                    message=f"Alert: The event '{event_to_delete.name}' scheduled for {event_to_delete.start_date} has been canceled."
                )
            
            event_to_delete.delete()
            return redirect('dashboard_page', page='event-list')
            
        context = {**base_context, 'events': Event.objects.all()}
        return render(request, template_name, context)

    # ---------------- MEMBERS & WISHLISTS ---------------- #
    elif template_name == 'add-event-member.html':
        if request.method == 'POST':
            email = request.POST.get('email', '').strip()
            event_id = request.POST.get('event_id')
            event_obj = Event.objects.get(pk=event_id)
            
            # NEW: Prevent Duplicate Members in the same event
            if Registration.objects.filter(email__iexact=email, event=event_obj).exists():
                context = {
                    **base_context, 
                    'error_msg': f"The user '{email}' is already registered for this event.",
                    'events': Event.objects.exclude(status__iexact='completed')
                }
                return render(request, template_name, context)

            Registration.objects.create(
                full_name=request.POST.get('full_name', ''),
                email=email,
                event=event_obj
            )
            return redirect('dashboard_page', page='join-event-list')
            
        context = {**base_context, 'events': Event.objects.exclude(status__iexact='completed')}
        return render(request, template_name, context)

    elif template_name == 'join-event-list.html':
        if request.method == 'POST' and request.POST.get('action') == 'delete':
            Registration.objects.filter(id=request.POST.get('item_id')).delete()
            return redirect('dashboard_page', page='join-event-list')
            
        context = {**base_context, 'registrations': Registration.objects.select_related('event').all()}
        return render(request, template_name, context)
    
    elif template_name == 'remove-event-member.html':
        if request.method == 'POST':
            Registration.objects.filter(id=request.POST.get('registration_id')).delete()
            return redirect('dashboard_page', page='join-event-list')
        context = {**base_context, 'registrations': Registration.objects.all()}
        return render(request, template_name, context)

    elif template_name == 'add-event-wish-user.html':
        if request.method == 'POST':
            Wishlist.objects.create(
                user_email=request.POST.get('user_email', ''),
                event=Event.objects.get(pk=request.POST.get('event_id'))
            )
            return redirect('dashboard_page', page='event-wish-list')
        context = {**base_context, 'events': Event.objects.all()}
        return render(request, template_name, context)

    elif template_name == 'event-wish-list.html':
        if request.method == 'POST' and request.POST.get('action') == 'delete':
            Wishlist.objects.filter(id=request.POST.get('item_id')).delete()
            return redirect('dashboard_page', page='event-wish-list')
            
        context = {**base_context, 'wishlists': Wishlist.objects.select_related('event').all()}
        return render(request, template_name, context)

    elif template_name == 'remove-event-user-wish.html':
        if request.method == 'POST':
            Wishlist.objects.filter(id=request.POST.get('wishlist_id')).delete()
            return redirect('dashboard_page', page='event-wish-list')
        context = {**base_context, 'wishlists': Wishlist.objects.all()}
        return render(request, template_name, context)

    # ---------------- PARTICIPANT PAGES ---------------- #
    elif template_name == 'available-events.html':
        if request.method == 'POST':
            action = request.POST.get('action')
            event_id = request.POST.get('event_id')
            event_obj = Event.objects.get(id=event_id)
            
            if action == 'register':
                # Check if they are already registered so we don't duplicate!
                if not Registration.objects.filter(email=request.user.email, event=event_obj).exists():
                    Registration.objects.create(
                        full_name=request.user.first_name or request.user.username,
                        email=request.user.email,
                        event=event_obj
                    )
                # Redirect them to their tickets after registering
                return redirect('participant_dashboard')
                
            elif action == 'wishlist':
                # Check if it's already in their wishlist
                if not Wishlist.objects.filter(user_email=request.user.email, event=event_obj).exists():
                    Wishlist.objects.create(
                        user_email=request.user.email,
                        event=event_obj
                    )
                # Redirect to the wishlist page
                return redirect('dashboard_page', page='my-wishlist')

        # If it's just a normal GET request, show the events
        active_events = Event.objects.filter(status__iexact='active').order_by('start_date')
        context = {**base_context, 'events': active_events}
        return render(request, template_name, context)

    elif template_name == 'my-wishlist.html':
        if request.method == 'POST':
            action = request.POST.get('action')
            
            if action == 'remove':
                wishlist_id = request.POST.get('wishlist_id')
                Wishlist.objects.filter(id=wishlist_id, user_email=request.user.email).delete()
                return redirect('dashboard_page', page='my-wishlist')

        # Show the user's personal wishlist
        user_wishlist = Wishlist.objects.filter(user_email=request.user.email).select_related('event')
        context = {**base_context, 'wishlists': user_wishlist}
        return render(request, template_name, context)

    return render(request, template_name, base_context)


# --- CUSTOM LOGOUT VIEW ---
def custom_logout(request):
    logout(request)
    return redirect('login')

def participant_portal(request):
    context = {}
    if request.method == 'POST':
        email = request.POST.get('email')
        
        # Search for any registrations matching this email
        tickets = Registration.objects.filter(email__iexact=email).select_related('event')
        
        if tickets.exists():
            context['tickets'] = tickets
            context['user_email'] = email
        else:
            context['error'] = "No tickets found for that email address."
            
    return render(request, 'participant-portal.html', context)

@csrf_exempt
def scan_ticket_api(request):
    if request.method == 'POST':
        try:
            # The camera sends the data here
            data = json.loads(request.body)
            scanned_uuid = data.get('ticket_id')
            
            # Look up the ticket in the database
            from event.models import Registration 
            ticket = Registration.objects.get(ticket_id=scanned_uuid)
            
            # Check the status
            if ticket.is_checked_in:
                return JsonResponse({
                    'status': 'warning', 
                    'message': f'Already Checked In: {ticket.email}'
                })
            else:
                # Mark them as checked in!
                ticket.is_checked_in = True
                ticket.save()
                return JsonResponse({
                    'status': 'success', 
                    'message': f'Success! Checked In: {ticket.email}'
                })
                
        except Registration.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Invalid Ticket! Fake or missing.'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': 'Scanner Error.'})
            
    return JsonResponse({'status': 'error', 'message': 'Invalid request method.'})

# --- 1. REGISTRATION LOGIC ---
def register(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        role = request.POST.get('role')
        name = request.POST.get('name', '')
        
        # Check if email already exists
        if User.objects.filter(username=email).exists() or User.objects.filter(email=email).exists():
            messages.error(request, 'An account with this email already exists. Please log in.')
            return redirect('login')
            
        # Create the new user
        user = User.objects.create(
            username=email, # Using email as the unique username
            email=email,
            password=make_password(password),
            first_name=name
        )
        
        # Assign the role!
        if role == 'admin':
            user.is_staff = True
        else:
            user.is_staff = False
        user.save()
        
        messages.success(request, 'Account created successfully! Please log in.')
        return redirect('login')
        
    return render(request, 'registration/register.html')

# --- 2. THE TRAFFIC CONTROLLER ---
@login_required(login_url='/')
def dashboard_router(request):
    if request.user.is_staff:
        return redirect('dashboard')
    else:
        return redirect('participant_dashboard')

def generate_participant_notifications(user):
    """
    Silently checks a user's tickets and generates alerts for upcoming or cancelled events.
    """
    today = date.today()
    tomorrow = today + timedelta(days=1)
    
    # 1. Check for Active upcoming events (Today or Tomorrow)
    active_tickets = Registration.objects.filter(email__iexact=user.email, event__status__iexact='active')
    
    for ticket in active_tickets:
        event = ticket.event
        msg = None
        
        # Trigger: Event is Today
        if event.start_date == today:
            msg = f"🚨 Reminder: '{event.name}' is happening TODAY at {event.venue}!"
            
        # Trigger: Event is Tomorrow
        elif event.start_date == tomorrow:
            msg = f"📅 Get ready! '{event.name}' is happening tomorrow at {event.venue}."
            
        # If we hit a trigger, create the notification using user_email!
        if msg and not Notification.objects.filter(user_email=user.email, message=msg).exists():
            Notification.objects.create(user_email=user.email, message=msg)

    # 2. Check for Cancelled events
    cancelled_tickets = Registration.objects.filter(email__iexact=user.email, event__status__iexact='cancelled')
    
    for ticket in cancelled_tickets:
        msg = f"❌ Alert: Unfortunately, '{ticket.event.name}' has been cancelled."
        if not Notification.objects.filter(user_email=user.email, message=msg).exists():
            Notification.objects.create(user_email=user.email, message=msg)
# --- 3. PARTICIPANT DASHBOARD (My Tickets) ---
@login_required(login_url='/')
def participant_dashboard(request):
    # Kick admins out of the participant view
    if request.user.is_staff:
        return redirect('dashboard')
        
    # Run the background scanner
    generate_participant_notifications(request.user)
        
    # Fetch tickets linked to this user's email
    tickets = Registration.objects.filter(email__iexact=request.user.email).select_related('event')
    
    # NEW: Fetch unread notifications using user_email!
    unread_notifs = Notification.objects.filter(user_email=request.user.email, is_read=False).order_by('-created_at')
    
    context = {
        'tickets': tickets,
        'user_name': request.user.first_name or request.user.username,
        'notifications': unread_notifs,
        'unread_count': unread_notifs.count(),
    }
    return render(request, 'participant-dashboard.html', context)

@login_required(login_url='/')
def ticket_detail(request, ticket_id):
    # Kick admins out of the participant view
    if request.user.is_staff:
        return redirect('dashboard')
        
    # Fetch the exact ticket, but ONLY if it belongs to the logged-in user!
    ticket = get_object_or_404(Registration, id=ticket_id, email__iexact=request.user.email)
    
    # We still need the notifications so the header bell works
    user_notifications = Notification.objects.filter(user_email=request.user.email, is_read=False).order_by('-created_at')
    
    context = {
        'ticket': ticket,
        'notifications': user_notifications,
        'unread_count': user_notifications.count(),
        # Use your existing profile pic function if you have it!
    }
    
    return render(request, 'ticket-detail.html', context)

# ---------------- CHATBOT API ---------------- #
# ---------------- CHATBOT API ---------------- #
def chatbot_api(request):
    if request.method == 'POST':
        try:
            # Read the JSON data sent from JavaScript
            data = json.loads(request.body)
            user_message = data.get('message', '').lower()
            
            # --- The Bot's Upgraded Brain (Admin & Participant Logic) ---
            
            # 1. Ticket & Registration Queries (Participant)
            if 'ticket' in user_message or 'register' in user_message:
                reply = "To get a ticket, head to 'Browse Events' and click 'Register Now'. Your QR code will instantly appear in 'My Tickets'!"
                
            # 2. QR Scanner Queries (Admin)
            elif 'scan' in user_message or 'qr' in user_message or 'check in' in user_message:
                reply = "Admins can use the 'QR Scanner' tool to scan participant tickets at the door. Once scanned, the ticket will be marked as 'Already Used'."
                
            # 3. Event Creation & Management (Admin)
            elif 'create event' in user_message or 'new event' in user_message or 'add event' in user_message:
                reply = "Admins can create events using the 'Create Event' page. Ensure you have created a Category first! Note: Past events can only be created if their status is set to 'Completed'."
                
            # 4. Deleting & Cancelling Events (Shared)
            elif 'cancel' in user_message or 'delete' in user_message:
                reply = "Admins can delete events from the 'Event List' page. If an active event is deleted, all registered members will receive an automatic notification and their tickets will expire."
                
            # 5. Category Queries (Admin)
            elif 'category' in user_message or 'categories' in user_message:
                reply = "Categories group your events (like Tech, Sports, etc.). Admins must create them in 'Create Category' before making an event. Manage them in the 'Category List'."
                
            # 6. Participant Management (Admin)
            elif 'member' in user_message or 'participant' in user_message or 'guest list' in user_message:
                reply = "Admins can manually assign tickets using 'Add Event Member', and view everyone registered globally in the 'Join Event List'. Participant counts also appear on the main Event List table."
                
            # 7. Wishlist Queries (Shared)
            elif 'wishlist' in user_message or 'heart' in user_message:
                reply = "Participants can save events for later using the heart icon. Admins can view the 'Event Wish List' to see which events are getting the most attention globally."
                
            # 8. Notifications Queries (Shared)
            elif 'notification' in user_message or 'alert' in user_message or 'bell' in user_message:
                reply = "The system automatically sends notifications for upcoming events (Today/Tomorrow) and alerts users if an event they registered for is cancelled."
                
            # 9. Greetings
            elif 'hello' in user_message or 'hi' in user_message or 'hey' in user_message:
                reply = "Hello! I am your automated Event Assistant. Ask me how to create events, scan QR codes, get tickets, or manage categories!"
                
            # 10. Fallback Catch-all
            else:
                reply = "I'm still learning the system! You can ask me about creating events, scanning QR codes, getting tickets, categories, or managing participants."
                
            return JsonResponse({'reply': reply})
        except Exception as e:
            return JsonResponse({'reply': 'Sorry, my circuits are crossed right now.'})
            
    return JsonResponse({'error': 'Invalid request'}, status=400)