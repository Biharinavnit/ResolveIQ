import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';

import {
  Ticket,
  TicketAnalytics,
  TicketPriority,
} from './models/ticket.model';
import { TicketService } from './services/ticket.service';
import { environment } from '../environments/environment';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './app.component.html',
  styleUrl: './app.component.css',
})
export class AppComponent implements OnInit {
  private readonly ticketService = inject(TicketService);

  tickets: Ticket[] = [];
  analytics: TicketAnalytics | null = null;
  selectedTicket: Ticket | null = null;

  searchQuery = '';
  statusFilter = 'all';
  priorityFilter = 'all';

  page = 1;
  totalCount = 0;
  hasNext = false;
  hasPrevious = false;

  loading = false;
  authRequired = false;
  errorMessage = '';

  // Quick API login form (Basic Auth fallback when opened outside Django session)
  authUsername = '';
  authPassword = '';

  // Create ticket form
  showCreateForm = false;
  newTitle = '';
  newPriority: TicketPriority = 'Medium';
  newContent = '';

  // Reply form
  replyMessage = '';

  readonly portalUrl = environment.apiUrl || 'http://127.0.0.1:8000';
  readonly statusOptions = ['To do', 'In progress', 'Done'];
  readonly priorityOptions: TicketPriority[] = ['Low', 'Medium', 'High', 'Urgent'];

  ngOnInit(): void {
    this.loadDashboard();
  }

  loadDashboard(): void {
    this.loading = true;
    this.errorMessage = '';
    this.authRequired = false;

    this.ticketService
      .getTickets(this.searchQuery, this.statusFilter, this.priorityFilter, this.page)
      .subscribe({
        next: (res) => {
          this.tickets = res.results;
          this.totalCount = res.count;
          this.hasNext = Boolean(res.next);
          this.hasPrevious = Boolean(res.previous);
          this.loading = false;
        },
        error: (err) => {
          this.loading = false;
          if (err.status === 401 || err.status === 403) {
            this.authRequired = true;
            this.tickets = [];
            this.analytics = null;
          } else {
            this.errorMessage = 'Failed to fetch tickets from DRF API. Ensure Django server is running on port 8000.';
          }
        },
      });

    this.ticketService.getAnalytics().subscribe({
      next: (stats) => {
        this.analytics = stats;
      },
      error: () => {
        // Handled by main list error state
      },
    });
  }

  onSearchSubmit(): void {
    this.page = 1;
    this.loadDashboard();
  }

  resetFilters(): void {
    this.searchQuery = '';
    this.statusFilter = 'all';
    this.priorityFilter = 'all';
    this.page = 1;
    this.loadDashboard();
  }

  goToPage(nextPage: number): void {
    if (nextPage < 1) {
      return;
    }
    this.page = nextPage;
    this.loadDashboard();
  }

  connectWithCredentials(): void {
    if (!this.authUsername.trim() || !this.authPassword) {
      this.errorMessage = 'Enter username and password to authenticate with the DRF API.';
      return;
    }
    this.ticketService.setBasicAuth(this.authUsername.trim(), this.authPassword);
    this.page = 1;
    this.loadDashboard();
  }

  openTicket(ticket: Ticket): void {
    this.ticketService.getTicketDetail(ticket.id).subscribe({
      next: (detail) => {
        this.selectedTicket = detail;
      },
      error: () => {
        this.errorMessage = 'Could not load ticket details (permission denied or network error).';
      },
    });
  }

  closeDetail(): void {
    this.selectedTicket = null;
    this.replyMessage = '';
  }

  submitCreateTicket(): void {
    if (!this.newTitle.trim() || !this.newContent.trim()) {
      this.errorMessage = 'Title and description are required.';
      return;
    }
    this.ticketService
      .createTicket({
        title: this.newTitle.trim(),
        priority: this.newPriority,
        ticket_content: this.newContent.trim(),
      })
      .subscribe({
        next: () => {
          this.newTitle = '';
          this.newPriority = 'Medium';
          this.newContent = '';
          this.showCreateForm = false;
          this.page = 1;
          this.loadDashboard();
        },
        error: () => {
          this.errorMessage = 'Failed to create ticket via DRF API.';
        },
      });
  }

  changeTicketPriority(ticket: Ticket, priority: TicketPriority): void {
    this.ticketService.updatePriority(ticket.id, priority).subscribe({
      next: (updated) => {
        this.selectedTicket = updated;
        this.loadDashboard();
      },
      error: () => {
        this.errorMessage = 'Failed to update priority.';
      },
    });
  }

  submitReply(): void {
    if (!this.selectedTicket || !this.replyMessage.trim()) {
      return;
    }
    const ticketId = this.selectedTicket.id;
    this.ticketService.addReply(ticketId, this.replyMessage.trim()).subscribe({
      next: () => {
        this.replyMessage = '';
        this.ticketService.getTicketDetail(ticketId).subscribe((detail) => {
          this.selectedTicket = detail;
        });
        this.loadDashboard();
      },
      error: () => {
        this.errorMessage = 'Failed to post reply.';
      },
    });
  }
}
