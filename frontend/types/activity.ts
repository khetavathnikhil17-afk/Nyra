export type NotificationCategory =
  | 'memory'
  | 'conversation'
  | 'voice'
  | 'project'
  | 'goal'
  | 'learning'
  | 'relationship'
  | 'system'
  | 'security';

export type NotificationPriority = 'low' | 'medium' | 'high';

export interface ActivityEvent {
  id: string;
  category: NotificationCategory;
  title: string;
  description: string;
  timestamp: number;
  read: boolean;
  priority: NotificationPriority;
  actionLabel?: string;
  actionHref?: string;
  relatedConversationId?: string;
  relatedMemoryIds?: string[];
}

export interface UpcomingItem {
  id: string;
  category: NotificationCategory;
  title: string;
  description: string;
  scheduledAt: number;
}

export interface TodaysLearning {
  items: string[];
  date: string;
}

export interface ActivityState {
  events: ActivityEvent[];
  upcoming: UpcomingItem[];
  today: TodaysLearning;
  unreadCount: number;
  searchQuery: string;
  selectedEvent: ActivityEvent | null;
}
