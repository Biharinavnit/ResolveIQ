from rest_framework.permissions import BasePermission


class IsTicketCreatorOrStaff(BasePermission):
    """Allow access only to the ticket's creator or staff users."""

    message = 'Only the ticket creator or staff members can access or modify this ticket.'

    def has_object_permission(self, request, view, obj):
        return bool(
            request.user
            and request.user.is_authenticated
            and (obj.created_by_id == request.user.id or request.user.is_staff)
        )
