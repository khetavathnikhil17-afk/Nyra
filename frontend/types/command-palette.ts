export type ResultCategory = 'conversations' | 'memories' | 'commands' | 'settings';

export interface CommandResult {
  id: string;
  category: ResultCategory;
  icon: string;
  title: string;
  subtitle?: string;
  shortcut?: string;
  action: () => void;
}

export interface RecentSearch {
  query: string;
  timestamp: number;
}
