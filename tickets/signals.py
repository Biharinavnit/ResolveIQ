from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Ticket, TicketReply
from .search import delete_ticket_from_index, index_ticket


@receiver(post_save, sender=Ticket)
def sync_ticket_to_elasticsearch(sender, instance, **kwargs):
    index_ticket(instance)


@receiver(post_save, sender=TicketReply)
def sync_reply_to_elasticsearch(sender, instance, **kwargs):
    index_ticket(instance.ticket)


@receiver(post_delete, sender=Ticket)
def remove_ticket_from_elasticsearch(sender, instance, **kwargs):
    delete_ticket_from_index(instance.id)
