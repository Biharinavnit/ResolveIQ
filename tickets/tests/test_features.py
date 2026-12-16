from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from tickets.models import Ticket, TicketPriority, TicketReply, TicketStatus
from tickets.search import search_ticket_ids, serialize_ticket_document


class ResolveIQSecurityAndDRFTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username='alice', password='StrongPassword1!')
        self.bob = User.objects.create_user(username='bob', password='StrongPassword1!')
        self.staff = User.objects.create_user(username='agent_sam', password='StrongPassword1!', is_staff=True)

        self.alice_ticket = Ticket(
            title='Payment gateway timeout',
            ticket_content='Checkout returns 504 on UPI payments.',
            priority=TicketPriority.high,
            status=TicketStatus.to_do,
            assignee=self.staff,
        )
        self.alice_ticket.save(user=self.alice)
        TicketReply.objects.create(
            ticket=self.alice_ticket,
            user=self.staff,
            message='Investigating gateway retry logs now.',
        )

        self.alice_done = Ticket(
            title='Dark mode contrast tweak',
            ticket_content='Button text looks dim on hover.',
            priority=TicketPriority.low,
            status=TicketStatus.done,
        )
        self.alice_done.save(user=self.alice)

        self.bob_ticket = Ticket(
            title='Bob private ticket',
            ticket_content='Confidential billing question.',
            priority=TicketPriority.medium,
        )
        self.bob_ticket.save(user=self.bob)

    # 1. Security bug fix tests for ticketView
    def test_ticket_view_blocks_other_non_staff_user_get_and_post(self):
        self.client.force_login(self.bob)

        get_resp = self.client.get(reverse('ticketsapp:ticketView', args=[self.alice_ticket.id]))
        self.assertEqual(get_resp.status_code, 403)

        post_reply_resp = self.client.post(
            reverse('ticketsapp:ticketView', args=[self.alice_ticket.id]),
            {'message': 'Unauthorized spoof reply'},
        )
        self.assertEqual(post_reply_resp.status_code, 403)
        self.assertFalse(
            TicketReply.objects.filter(ticket=self.alice_ticket, message='Unauthorized spoof reply').exists()
        )

        post_priority_resp = self.client.post(
            reverse('ticketsapp:ticketView', args=[self.alice_ticket.id]),
            {'priority': TicketPriority.low},
        )
        self.assertEqual(post_priority_resp.status_code, 403)
        self.alice_ticket.refresh_from_db()
        self.assertEqual(self.alice_ticket.priority, TicketPriority.high)

    def test_ticket_view_allows_creator_and_staff(self):
        self.client.force_login(self.alice)
        creator_resp = self.client.get(reverse('ticketsapp:ticketView', args=[self.alice_ticket.id]))
        self.assertEqual(creator_resp.status_code, 200)

        self.client.force_login(self.staff)
        staff_get = self.client.get(reverse('ticketsapp:ticketView', args=[self.alice_ticket.id]))
        self.assertEqual(staff_get.status_code, 200)

        staff_post = self.client.post(
            reverse('ticketsapp:ticketView', args=[self.alice_ticket.id]),
            {'message': 'Staff update verified'},
        )
        self.assertEqual(staff_post.status_code, 302)
        self.assertTrue(TicketReply.objects.filter(ticket=self.alice_ticket, message='Staff update verified').exists())

    # 2. DRF REST API, permissions & pagination tests
    def test_drf_api_requires_authentication(self):
        resp = self.client.get(reverse('ticketsapp:api_tickets'))
        self.assertEqual(resp.status_code, 403)

    def test_drf_api_permissions_block_other_user(self):
        self.client.force_login(self.bob)

        detail_resp = self.client.get(reverse('ticketsapp:api_ticket_detail', args=[self.alice_ticket.id]))
        self.assertEqual(detail_resp.status_code, 403)

        patch_resp = self.client.patch(
            reverse('ticketsapp:api_ticket_detail', args=[self.alice_ticket.id]),
            data={'priority': TicketPriority.low},
            content_type='application/json',
        )
        self.assertEqual(patch_resp.status_code, 403)

        reply_resp = self.client.post(
            reverse('ticketsapp:api_ticket_replies', args=[self.alice_ticket.id]),
            data={'message': 'Unauthorized API reply'},
            content_type='application/json',
        )
        self.assertEqual(reply_resp.status_code, 403)

    def test_drf_api_crud_pagination_and_role_permissions(self):
        # Create 10 more tickets for Alice (total 12) to verify PageNumberPagination (PAGE_SIZE=10)
        for i in range(10):
            t = Ticket(title=f'Extra ticket {i}', ticket_content=f'Body {i}', priority=TicketPriority.medium)
            t.save(user=self.alice)

        self.client.force_login(self.alice)
        page1 = self.client.get(reverse('ticketsapp:api_tickets'))
        self.assertEqual(page1.status_code, 200)
        p1_data = page1.json()
        self.assertEqual(p1_data['count'], 12)
        self.assertEqual(len(p1_data['results']), 10)
        self.assertIsNotNone(p1_data['next'])

        page2 = self.client.get(reverse('ticketsapp:api_tickets'), {'page': 2})
        self.assertEqual(page2.status_code, 200)
        self.assertEqual(len(page2.json()['results']), 2)

        # Search across replies text in ORM fallback
        reply_search = self.client.get(reverse('ticketsapp:api_tickets'), {'q': 'retry logs'})
        self.assertEqual(reply_search.status_code, 200)
        self.assertEqual(reply_search.json()['count'], 1)
        self.assertEqual(reply_search.json()['results'][0]['id'], self.alice_ticket.id)

        # Create ticket via DRF
        create_resp = self.client.post(
            reverse('ticketsapp:api_tickets'),
            data={'title': 'DRF ticket', 'priority': TicketPriority.high, 'ticket_content': 'Created via DRF'},
            content_type='application/json',
        )
        self.assertEqual(create_resp.status_code, 201)
        new_id = create_resp.json()['id']

        # Creator cannot change status directly
        non_staff_status = self.client.patch(
            reverse('ticketsapp:api_ticket_detail', args=[new_id]),
            data={'status': TicketStatus.done},
            content_type='application/json',
        )
        self.assertEqual(non_staff_status.status_code, 400)

        # Creator can change priority
        creator_pri = self.client.patch(
            reverse('ticketsapp:api_ticket_detail', args=[new_id]),
            data={'priority': TicketPriority.low},
            content_type='application/json',
        )
        self.assertEqual(creator_pri.status_code, 200)
        self.assertEqual(creator_pri.json()['priority'], TicketPriority.low)

        # Staff can change status via DRF
        self.client.force_login(self.staff)
        staff_status = self.client.patch(
            reverse('ticketsapp:api_ticket_detail', args=[new_id]),
            data={'status': TicketStatus.in_progress},
            content_type='application/json',
        )
        self.assertEqual(staff_status.status_code, 200)
        self.assertEqual(staff_status.json()['status'], TicketStatus.in_progress)

        # Staff can reply via DRF
        staff_reply = self.client.post(
            reverse('ticketsapp:api_ticket_replies', args=[new_id]),
            data={'message': 'Staff investigating via DRF'},
            content_type='application/json',
        )
        self.assertEqual(staff_reply.status_code, 201)

    # 3. Dashboard analytics & priority filter tests
    def test_dashboard_analytics_status_and_priority_counts(self):
        self.client.force_login(self.alice)

        resp = self.client.get(reverse('ticketsapp:index'), {'priority': TicketPriority.high})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(list(resp.context['tickets']), [self.alice_ticket])

        analytics = resp.context['analytics']
        self.assertEqual(analytics['total'], 2)
        self.assertEqual(analytics['by_status']['todo'], 1)
        self.assertEqual(analytics['by_status']['done'], 1)
        self.assertEqual(analytics['by_priority']['high'], 1)
        self.assertEqual(analytics['by_priority']['low'], 1)

        api_analytics = self.client.get(reverse('ticketsapp:api_analytics'))
        self.assertEqual(api_analytics.status_code, 200)
        self.assertEqual(api_analytics.json()['total'], 2)
        self.assertEqual(api_analytics.json()['by_priority']['high'], 1)

    # 4. Elasticsearch indexing & full-text search integration test (mocked client)
    @override_settings(ELASTICSEARCH_URL='http://localhost:9200', ELASTICSEARCH_INDEX='resolveiq_test')
    @patch('tickets.search.get_es_client')
    def test_elasticsearch_document_and_search(self, mock_get_es):
        doc = serialize_ticket_document(self.alice_ticket)
        self.assertIn('gateway retry logs', doc['replies_text'])
        self.assertEqual(doc['title'], 'Payment gateway timeout')

        mock_client = MagicMock()
        mock_client.indices.exists.return_value = True
        mock_client.search.return_value = {'hits': {'hits': [{'_id': str(self.alice_ticket.id)}]}}
        mock_get_es.return_value = mock_client

        ids = search_ticket_ids('retry logs', user=self.alice)
        self.assertEqual(ids, [self.alice_ticket.id])
        mock_client.search.assert_called_once()
