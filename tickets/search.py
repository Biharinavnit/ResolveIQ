import logging

from django.conf import settings

logger = logging.getLogger(__name__)


def is_elasticsearch_enabled():
    """Return True when ELASTICSEARCH_URL is configured."""
    return bool(getattr(settings, 'ELASTICSEARCH_URL', '').strip())


def get_es_client():
    """Return an Elasticsearch client instance if enabled, else None."""
    if not is_elasticsearch_enabled():
        return None
    from elasticsearch import Elasticsearch

    return Elasticsearch(settings.ELASTICSEARCH_URL, request_timeout=2)


def ensure_index(client):
    """Ensure the ResolveIQ tickets index exists in Elasticsearch."""
    index_name = settings.ELASTICSEARCH_INDEX
    if not client.indices.exists(index=index_name):
        client.indices.create(
            index=index_name,
            mappings={
                'properties': {
                    'id': {'type': 'integer'},
                    'title': {'type': 'text'},
                    'ticket_content': {'type': 'text'},
                    'replies_text': {'type': 'text'},
                    'status': {'type': 'keyword'},
                    'priority': {'type': 'keyword'},
                    'created_by_id': {'type': 'integer'},
                    'assignee': {'type': 'keyword'},
                }
            },
        )


def serialize_ticket_document(ticket):
    """Build an Elasticsearch document covering title, description, and all replies."""
    replies_text = ' '.join(ticket.replies.values_list('message', flat=True))
    return {
        'id': ticket.id,
        'title': ticket.title,
        'ticket_content': ticket.ticket_content,
        'replies_text': replies_text,
        'status': ticket.status,
        'priority': ticket.priority,
        'created_by_id': ticket.created_by_id,
        'assignee': ticket.assignee.username if ticket.assignee else '',
    }


def index_ticket(ticket):
    """Index or update a Ticket document in Elasticsearch if configured."""
    client = get_es_client()
    if client is None or not ticket.pk:
        return False
    try:
        ensure_index(client)
        client.index(
            index=settings.ELASTICSEARCH_INDEX,
            id=str(ticket.pk),
            document=serialize_ticket_document(ticket),
            refresh=True,
        )
        return True
    except Exception as exc:
        logger.warning('Elasticsearch index failed for ticket %s: %s', ticket.pk, exc)
        return False


def delete_ticket_from_index(ticket_id):
    """Remove a deleted Ticket document from Elasticsearch if configured."""
    client = get_es_client()
    if client is None:
        return False
    try:
        client.delete(
            index=settings.ELASTICSEARCH_INDEX,
            id=str(ticket_id),
            ignore=[404],
            refresh=True,
        )
        return True
    except Exception as exc:
        logger.warning('Elasticsearch delete failed for ticket %s: %s', ticket_id, exc)
        return False


def reindex_all_tickets():
    """Index all tickets from the database into Elasticsearch."""
    from .models import Ticket

    client = get_es_client()
    if client is None:
        return 0
    ensure_index(client)
    count = 0
    for ticket in Ticket.objects.select_related('assignee').all():
        client.index(
            index=settings.ELASTICSEARCH_INDEX,
            id=str(ticket.pk),
            document=serialize_ticket_document(ticket),
        )
        count += 1
    client.indices.refresh(index=settings.ELASTICSEARCH_INDEX)
    return count


def search_ticket_ids(query, user=None):
    """Search title, description, and replies via Elasticsearch.

    Returns a list of matching ticket IDs when Elasticsearch succeeds,
    or None if Elasticsearch is disabled or unreachable (triggering ORM fallback).
    """
    query = (query or '').strip()
    if not query or not is_elasticsearch_enabled():
        return None

    client = get_es_client()
    if client is None:
        return None

    try:
        ensure_index(client)
        must_clauses = [
            {
                'multi_match': {
                    'query': query,
                    'fields': ['title^3', 'ticket_content^2', 'replies_text'],
                    'fuzziness': 'AUTO',
                }
            }
        ]
        filter_clauses = []
        if user is not None and not user.is_staff:
            filter_clauses.append({'term': {'created_by_id': user.id}})

        resp = client.search(
            index=settings.ELASTICSEARCH_INDEX,
            query={'bool': {'must': must_clauses, 'filter': filter_clauses}},
            size=100,
            _source=False,
        )
        return [int(hit['_id']) for hit in resp['hits']['hits']]
    except Exception as exc:
        logger.warning('Elasticsearch search failed, falling back to ORM: %s', exc)
        return None
