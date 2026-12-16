export type TicketStatus = 'To do' | 'In progress' | 'Done';
export type TicketPriority = 'Low' | 'Medium' | 'High' | 'Urgent';

export interface TicketReply {
  id: number;
  user: string;
  message: string;
  timestamp: string;
}

export interface Ticket {
  id: number;
  title: string;
  ticket_content: string;
  status: TicketStatus;
  priority: TicketPriority;
  assignee: string | null;
  created_by: string;
  publication_date: string;
  update_date: string;
  reply_count: number;
  replies?: TicketReply[];
}

export interface PaginatedTicketsResponse {
  count: number;
  next: string | null;
  previous: string | null;
  results: Ticket[];
}

export interface TicketAnalytics {
  total: number;
  by_status: {
    todo: number;
    in_progress: number;
    done: number;
  };
  by_priority: {
    urgent: number;
    high: number;
    medium: number;
    low: number;
  };
  open_high_priority: number;
  resolution_rate: number;
}

export interface CreateTicketPayload {
  title: string;
  priority: TicketPriority;
  ticket_content: string;
}
