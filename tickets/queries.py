from django.db.models import Count, Q
from .models import Ticket, TicketPriority, TicketStatus


def get_user_tickets(user):
    """Return tickets created by the given user with related user fields."""
    return Ticket.objects.filter(created_by=user).select_related('assignee', 'created_by')


def filter_tickets(queryset, query='', status='', priority=''):
    """Apply server-side search and status/priority filters to a Ticket queryset."""
    query = (query or '').strip()
    status = (status or '').strip()
    priority = (priority or '').strip()

    if query:
        q_filter = (
            Q(title__icontains=query)
            | Q(ticket_content__icontains=query)
            | Q(assignee__username__icontains=query)
        )
        numeric_part = query.lstrip('#')
        if numeric_part.isdigit():
            q_filter |= Q(id=int(numeric_part))
        queryset = queryset.filter(q_filter)

    if status and status.lower() != 'all':
        queryset = queryset.filter(status__iexact=status)

    if priority and priority.lower() != 'all':
        queryset = queryset.filter(priority__iexact=priority)

    return queryset.order_by('-update_date')


def build_ticket_analytics(queryset):
    """Compute status, priority, and resolution analytics in a single query."""
    stats = queryset.aggregate(
        total=Count('id'),
        todo=Count('id', filter=Q(status=TicketStatus.to_do)),
        in_progress=Count('id', filter=Q(status=TicketStatus.in_progress)),
        done=Count('id', filter=Q(status=TicketStatus.done)),
        urgent=Count('id', filter=Q(priority=TicketPriority.urgent)),
        high=Count('id', filter=Q(priority=TicketPriority.high)),
        medium=Count('id', filter=Q(priority=TicketPriority.medium)),
        low=Count('id', filter=Q(priority=TicketPriority.low)),
        open_high_priority=Count(
            'id',
            filter=Q(priority__in=[TicketPriority.high, TicketPriority.urgent])
            & ~Q(status=TicketStatus.done),
        ),
    )

    total = stats['total'] or 0
    pct = lambda count: round((count / total) * 100) if total > 0 else 0

    return {
        'total': total,
        'by_status': {
            'todo': stats['todo'] or 0,
            'in_progress': stats['in_progress'] or 0,
            'done': stats['done'] or 0,
        },
        'by_priority': {
            'urgent': stats['urgent'] or 0,
            'high': stats['high'] or 0,
            'medium': stats['medium'] or 0,
            'low': stats['low'] or 0,
        },
        'open_high_priority': stats['open_high_priority'] or 0,
        'resolution_rate': pct(stats['done'] or 0),
        'percentages': {
            'todo': pct(stats['todo'] or 0),
            'in_progress': pct(stats['in_progress'] or 0),
            'done': pct(stats['done'] or 0),
            'urgent': pct(stats['urgent'] or 0),
            'high': pct(stats['high'] or 0),
            'medium': pct(stats['medium'] or 0),
            'low': pct(stats['low'] or 0),
        },
    }
