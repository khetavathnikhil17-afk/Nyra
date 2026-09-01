export type MemoryCategory =
  | 'pinned'
  | 'preferences'
  | 'projects'
  | 'relationships'
  | 'goals'
  | 'habits'
  | 'dates'
  | 'conversations';

export interface Memory {
  id: string;
  content: string;
  category: MemoryCategory;
  confidence: number;
  importance: number;
  emotion_tag: string | null;
  tags: string[];
  learned_at: string;
  source: string;
  related_ids: string[];
  pinned: boolean;
}

export interface MemoryStats {
  total: number;
  pinned: number;
  projects: number;
  preferences: number;
  longest_conversation: number;
  relationship_score: number;
  avg_confidence: number;
}

export interface TodaysMemory {
  content: string;
  category: MemoryCategory;
  learned_at: string;
}

export interface GraphNode {
  id: string;
  label: string;
  type: 'memory' | 'person' | 'project' | 'goal' | 'preference';
  x: number;
  y: number;
}

export interface GraphEdge {
  from: string;
  to: string;
}
