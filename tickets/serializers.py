from rest_framework import serializers

from .models import Ticket, TicketPriority, TicketReply, TicketStatus


class TicketReplySerializer(serializers.ModelSerializer):
    """Serializer for threaded ticket replies."""

    user = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = TicketReply
        fields = ['id', 'user', 'message', 'timestamp']
        read_only_fields = ['id', 'user', 'timestamp']


class TicketSerializer(serializers.ModelSerializer):
    """Serializer for listing, creating, and viewing tickets."""

    assignee = serializers.CharField(source='assignee.username', read_only=True, default=None)
    created_by = serializers.CharField(source='created_by.username', read_only=True)
    reply_count = serializers.SerializerMethodField()
    replies = TicketReplySerializer(many=True, read_only=True)

    class Meta:
        model = Ticket
        fields = [
            'id',
            'title',
            'ticket_content',
            'status',
            'priority',
            'assignee',
            'created_by',
            'publication_date',
            'update_date',
            'reply_count',
            'replies',
        ]
        read_only_fields = ['id', 'assignee', 'created_by', 'publication_date', 'update_date', 'reply_count', 'replies']

    def get_reply_count(self, obj):
        annotated = getattr(obj, 'reply_count', None)
        if annotated is not None:
            return annotated
        return obj.replies.count()

    def validate_status(self, value):
        request = self.context.get('request')
        if self.instance and request and not request.user.is_staff:
            if value != self.instance.status:
                raise serializers.ValidationError('Only staff members can change ticket status.')
        if value not in TicketStatus.values:
            raise serializers.ValidationError(f"Invalid status. Choose from: {', '.join(TicketStatus.values)}")
        return value

    def validate_priority(self, value):
        if value not in TicketPriority.values:
            raise serializers.ValidationError(f"Invalid priority. Choose from: {', '.join(TicketPriority.values)}")
        return value

    def create(self, validated_data):
        request = self.context['request']
        validated_data.pop('status', None)
        ticket = Ticket(**validated_data)
        ticket.save(user=request.user)
        return ticket
