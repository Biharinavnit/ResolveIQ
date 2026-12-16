import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpHeaders, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  CreateTicketPayload,
  PaginatedTicketsResponse,
  Ticket,
  TicketAnalytics,
  TicketPriority,
  TicketReply,
} from '../models/ticket.model';

@Injectable({ providedIn: 'root' })
export class TicketService {
  private readonly http = inject(HttpClient);
  private basicAuthHeader: string | null = null;

  setBasicAuth(username: string, password: string): void {
    if (username && password) {
      this.basicAuthHeader = 'Basic ' + btoa(`${username}:${password}`);
    } else {
      this.basicAuthHeader = null;
    }
  }

  clearBasicAuth(): void {
    this.basicAuthHeader = null;
  }

  private requestOptions(): { withCredentials: boolean; headers?: HttpHeaders } {
    if (this.basicAuthHeader) {
      return {
        withCredentials: true,
        headers: new HttpHeaders({ Authorization: this.basicAuthHeader }),
      };
    }
    return { withCredentials: true };
  }

  getTickets(
    query: string,
    status: string,
    priority: string,
    page: number
  ): Observable<PaginatedTicketsResponse> {
    let params = new HttpParams().set('page', String(page));
    if (query.trim()) {
      params = params.set('q', query.trim());
    }
    if (status && status !== 'all') {
      params = params.set('status', status);
    }
    if (priority && priority !== 'all') {
      params = params.set('priority', priority);
    }

    return this.http.get<PaginatedTicketsResponse>('/tickets/api/tickets/', {
      ...this.requestOptions(),
      params,
    });
  }

  getAnalytics(): Observable<TicketAnalytics> {
    return this.http.get<TicketAnalytics>('/tickets/api/analytics/', this.requestOptions());
  }

  getTicketDetail(ticketId: number): Observable<Ticket> {
    return this.http.get<Ticket>(`/tickets/api/tickets/${ticketId}/`, this.requestOptions());
  }

  createTicket(payload: CreateTicketPayload): Observable<Ticket> {
    return this.http.post<Ticket>('/tickets/api/tickets/', payload, this.requestOptions());
  }

  updatePriority(ticketId: number, priority: TicketPriority): Observable<Ticket> {
    return this.http.patch<Ticket>(
      `/tickets/api/tickets/${ticketId}/`,
      { priority },
      this.requestOptions()
    );
  }

  addReply(ticketId: number, message: string): Observable<TicketReply> {
    return this.http.post<TicketReply>(
      `/tickets/api/tickets/${ticketId}/replies/`,
      { message },
      this.requestOptions()
    );
  }
}
