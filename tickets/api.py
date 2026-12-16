import json
from functools import wraps

from django.db.models import Count
from django.http import JsonResponse

from .forms import TicketForm, TicketReplyForm
from .models import Ticket, TicketPriority
from .queries import build_ticket_analytics, filter_tickets, get_user_tickets


def api_login_required(view_func):
    """Return 401 JSON instead of redirecting when an API caller is unauthenticated."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({'error': 'Authentication required'}, status=401)
        return view_func(request, *args, **kwargs)

    return wrapper


def _parse_json_body(request):
    """Parse JSON request body and return (data, error_response)."""
    try:
        data = json.loads(request.body.decode('utf-8') or '{}')
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, JsonResponse({'error': 'Invalid JSON payload'}, status=400)
    if not isinstance(data, dict):
        return None, JsonResponse({'error': 'JSON body must be an object'}, status=400)
    return data, None


def _serialize_reply(reply):
    """Serialize a TicketReply model instance to a JSON-safe dictionary."""
    return {
        'id': reply.id,
        'user': reply.user.username,
        'message': reply.message,
        'timestamp': reply.timestamp.isoformat(),
    }


def _serialize_ticket(ticket, include_replies=False):
    """Serialize a Ticket model instance to a JSON-safe dictionary."""
    reply_count = getattr(ticket, 'reply_count', None)
    if reply_count is None:
        reply_count = ticket.replies.count()

    payload = {
        'id': ticket.id,
        'title': ticket.title,
        'ticket_content': ticket.ticket_content,
        'status': ticket.status,
        'priority': ticket.priority,
        'assignee': ticket.assignee.username if ticket.assignee else None,
        'created_by': ticket.created_by.username,
        'publication_date': ticket.publication_date.isoformat(),
        'update_date': ticket.update_date.isoformat(),
        'reply_count': reply_count,
    }
    if include_replies:
        replies = ticket.replies.select_related('user').order_by('timestamp')
        payload['replies'] = [_serialize_reply(reply) for reply in replies]
    return payload


@api_login_required
def tickets_collection_api(request):
    """List filtered tickets (GET) or create a new ticket (POST)."""
    if request.method == 'GET':
        qs = get_user_tickets(request.user).annotate(reply_count=Count('replies'))
        filtered = filter_tickets(
            qs,
            query=request.GET.get('q', ''),
            status=request.GET.get('status', ''),
            priority=request.GET.get('priority', ''),
        )
        results = [_serialize_ticket(ticket) for ticket in filtered]
        return JsonResponse({'count': len(results), 'results': results}, status=200)

    if request.method == 'POST':
        data, err = _parse_json_body(request)
        if err:
            return err

        payload = {
            'title': data.get('title', ''),
            'priority': data.get('priority') or TicketPriority.medium,
            'ticket_content': data.get('ticket_content', ''),
        }
        form = TicketForm(payload)
        if not form.is_valid():
            return JsonResponse({'errors': form.errors}, status=400)

        ticket = form.save(commit=False)
        ticket.save(user=request.user)
        return JsonResponse(_serialize_ticket(ticket), status=201)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@api_login_required
def ticket_detail_api(request, ticket_id):
    """Retrieve (GET), partially update (PATCH), or delete (DELETE) a user's ticket."""
    ticket = Ticket.objects.filter(id=ticket_id, created_by=request.user).select_related('assignee', 'created_by').first()
    if not ticket:
        return JsonResponse({'error': 'Ticket not found'}, status=404)

    if request.method == 'GET':
        return JsonResponse(_serialize_ticket(ticket, include_replies=True), status=200)

    if request.method == 'PATCH':
        data, err = _parse_json_body(request)
        if err:
            return err

        if 'priority' in data:
            if data['priority'] not in TicketPriority.values:
                return JsonResponse(
                    {'error': f"Invalid priority. Choose from: {', '.join(TicketPriority.values)}"},
                    status=400,
                )
            ticket.priority = data['priority']
        if 'title' in data:
            title = str(data['title']).strip()
            if not title or len(title) > 150:
                return JsonResponse({'error': 'Title must be 1 to 150 characters.'}, status=400)
            ticket.title = title
        if 'ticket_content' in data:
            content = str(data['ticket_content']).strip()
            if not content:
                return JsonResponse({'error': 'Ticket content cannot be empty.'}, status=400)
            ticket.ticket_content = content

        ticket.save()
        return JsonResponse(_serialize_ticket(ticket, include_replies=True), status=200)

    if request.method == 'DELETE':
        ticket.delete()
        return JsonResponse({'deleted': True, 'id': ticket_id}, status=200)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@api_login_required
def ticket_replies_api(request, ticket_id):
    """Post a reply to a user's ticket (POST)."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    ticket = Ticket.objects.filter(id=ticket_id, created_by=request.user).first()
    if not ticket:
        return JsonResponse({'error': 'Ticket not found'}, status=404)

    data, err = _parse_json_body(request)
    if err:
        return err

    form = TicketReplyForm({'message': data.get('message', '')})
    if not form.is_valid():
        return JsonResponse({'errors': form.errors}, status=400)

    reply = form.save(commit=False)
    reply.ticket = ticket
    reply.user = request.user
    reply.save()
    return JsonResponse(_serialize_reply(reply), status=201)


@api_login_required
def analytics_api(request):
    """Return dashboard analytics for the authenticated user's tickets."""
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    analytics = build_ticket_analytics(get_user_tickets(request.user))
    return JsonResponse(analytics, status=200)
