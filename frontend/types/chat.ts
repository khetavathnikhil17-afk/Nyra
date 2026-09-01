export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ContextData {
  mood: string | null;
  relationship_stage: string | null;
  recent_memories: { content: string; created_at: string }[];
  today_summary: string | null;
  insights: string[];
  memory_timeline: { date: string; count: number }[];
}

export type VoiceState = 'idle' | 'listening' | 'processing' | 'speaking';
