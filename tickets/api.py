from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Ticket
from .permissions import IsTicketCreatorOrStaff
from .queries import build_ticket_analytics, filter_tickets, get_user_tickets
from .serializers import TicketReplySerializer, TicketSerializer


class TicketListCreateAPIView(generics.ListCreateAPIView):
    """DRF endpoint to list filtered/paginated tickets or create a new ticket."""

    serializer_class = TicketSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = get_user_tickets(self.request.user).annotate(reply_count=Count('replies', distinct=True))
        return filter_tickets(
            qs,
            query=self.request.GET.get('q', ''),
            status=self.request.GET.get('status', ''),
            priority=self.request.GET.get('priority', ''),
            user=self.request.user,
        )


class TicketRetrieveUpdateDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    """DRF endpoint to retrieve, update, or delete a ticket (creator or staff only)."""

    serializer_class = TicketSerializer
    permission_classes = [permissions.IsAuthenticated, IsTicketCreatorOrStaff]
    lookup_url_kwarg = 'ticket_id'

    def get_queryset(self):
        return Ticket.objects.select_related('assignee', 'created_by').prefetch_related('replies__user')


class TicketReplyCreateAPIView(APIView):
    """DRF endpoint to add a reply to a ticket (creator or staff only)."""

    permission_classes = [permissions.IsAuthenticated, IsTicketCreatorOrStaff]

    def post(self, request, ticket_id):
        ticket = get_object_or_404(Ticket, id=ticket_id)
        self.check_object_permissions(request, ticket)

        serializer = TicketReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(ticket=ticket, user=request.user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class TicketAnalyticsAPIView(APIView):
    """DRF endpoint returning status and priority analytics counts."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        analytics = build_ticket_analytics(get_user_tickets(request.user))
        return Response(analytics, status=status.HTTP_200_OK)
