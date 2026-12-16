from django.core.management.base import BaseCommand

from tickets.search import is_elasticsearch_enabled, reindex_all_tickets


class Command(BaseCommand):
    help = 'Index all tickets (title, description, and replies) into Elasticsearch.'

    def handle(self, *args, **options):
        if not is_elasticsearch_enabled():
            self.stdout.write(self.style.WARNING('ELASTICSEARCH_URL is not configured; skipping reindex.'))
            return
        count = reindex_all_tickets()
        self.stdout.write(self.style.SUCCESS(f'Indexed {count} ticket(s) into Elasticsearch.'))
