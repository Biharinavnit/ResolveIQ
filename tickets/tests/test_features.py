import json
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from tickets.models import Ticket, TicketPriority, TicketStatus


class ResolveIQFeatureTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='alice', password='StrongPassword1!')
        self.other_user = User.objects.create_user(username='bob', password='StrongPassword1!')
        self.staff = User.objects.create_user(username='agent_sam', password='StrongPassword1!', is_staff=True)

        self.t1 = Ticket(
            title='Payment gateway timeout',
            ticket_content='Checkout returns 504 on UPI payments.',
            priority=TicketPriority.urgent,
            status=TicketStatus.to_do,
            assignee=self.staff,
        )
        self.t1.save(user=self.user)

        self.t2 = Ticket(
            title='Dark mode contrast tweak',
            ticket_content='Button text looks dim on hover.',
            priority=TicketPriority.low,
            status=TicketStatus.done,
        )
        self.t2.save(user=self.user)

        self.other_ticket = Ticket(
            title='Bob private ticket',
            ticket_content='Should not appear for Alice.',
            priority=TicketPriority.high,
        )
        self.other_ticket.save(user=self.other_user)

    def test_create_ticket_with_priority_and_inline_update(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('ticketsapp:create_ticket'),
            {
                'title': 'Login SSO fails',
                'priority': TicketPriority.high,
                'ticket_content': 'Redirect loop after OAuth callback.',
            },
        )
        self.assertEqual(resp.status_code, 302)
        created = Ticket.objects.get(title='Login SSO fails')
        self.assertEqual(created.priority, TicketPriority.high)

        update_resp = self.client.post(
            reverse('ticketsapp:ticketView', args=[created.id]),
            {'priority': TicketPriority.urgent},
        )
        self.assertEqual(update_resp.status_code, 302)
        created.refresh_from_db()
        self.assertEqual(created.priority, TicketPriority.urgent)

    def test_server_side_search_filters_and_analytics_context(self):
        self.client.force_login(self.user)

        resp = self.client.get(reverse('ticketsapp:index'), {'q': 'gateway'})
        self.assertEqual(resp.status_code, 200)
        tickets = list(resp.context['tickets'])
        self.assertEqual(tickets, [self.t1])

        analytics = resp.context['analytics']
        self.assertEqual(analytics['total'], 2)
        self.assertEqual(analytics['by_status']['todo'], 1)
        self.assertEqual(analytics['by_status']['done'], 1)
        self.assertEqual(analytics['by_priority']['urgent'], 1)
        self.assertEqual(analytics['by_priority']['low'], 1)
        self.assertEqual(analytics['open_high_priority'], 1)
        self.assertEqual(analytics['resolution_rate'], 50)

        id_resp = self.client.get(reverse('ticketsapp:index'), {'q': f'#{self.t2.id}'})
        self.assertEqual(list(id_resp.context['tickets']), [self.t2])

        pri_resp = self.client.get(reverse('ticketsapp:index'), {'priority': 'Urgent'})
        self.assertEqual(list(pri_resp.context['tickets']), [self.t1])

    def test_rest_api_requires_auth(self):
        resp = self.client.get(reverse('ticketsapp:api_tickets'))
        self.assertEqual(resp.status_code, 401)

    def test_rest_api_crud_replies_and_analytics(self):
        self.client.force_login(self.user)

        # List with server-side query filter
        list_resp = self.client.get(reverse('ticketsapp:api_tickets'), {'q': 'agent_sam'})
        self.assertEqual(list_resp.status_code, 200)
        list_data = list_resp.json()
        self.assertEqual(list_data['count'], 1)
        self.assertEqual(list_data['results'][0]['id'], self.t1.id)
        self.assertEqual(list_data['results'][0]['priority'], 'Urgent')

        # Create ticket via JSON API
        create_resp = self.client.post(
            reverse('ticketsapp:api_tickets'),
            data=json.dumps({
                'title': 'API created ticket',
                'priority': 'High',
                'ticket_content': 'Created via REST API',
            }),
            content_type='application/json',
        )
        self.assertEqual(create_resp.status_code, 201)
        new_id = create_resp.json()['id']

        # Post reply via JSON API
        reply_resp = self.client.post(
            reverse('ticketsapp:api_ticket_replies', args=[new_id]),
            data=json.dumps({'message': 'Adding diagnostic logs.'}),
            content_type='application/json',
        )
        self.assertEqual(reply_resp.status_code, 201)

        # PATCH priority via JSON API
        patch_resp = self.client.patch(
            reverse('ticketsapp:api_ticket_detail', args=[new_id]),
            data=json.dumps({'priority': 'Urgent'}),
            content_type='application/json',
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.json()['priority'], 'Urgent')
        self.assertEqual(len(patch_resp.json()['replies']), 1)

        # Isolation check: cannot access other user's ticket
        forbidden_resp = self.client.get(reverse('ticketsapp:api_ticket_detail', args=[self.other_ticket.id]))
        self.assertEqual(forbidden_resp.status_code, 404)

        # Analytics endpoint
        analytics_resp = self.client.get(reverse('ticketsapp:api_analytics'))
        self.assertEqual(analytics_resp.status_code, 200)
        self.assertEqual(analytics_resp.json()['total'], 3)
        self.assertEqual(analytics_resp.json()['by_priority']['urgent'], 2)

        # Delete via JSON API
        del_resp = self.client.delete(reverse('ticketsapp:api_ticket_detail', args=[new_id]))
        self.assertEqual(del_resp.status_code, 200)
        self.assertFalse(Ticket.objects.filter(id=new_id).exists())
