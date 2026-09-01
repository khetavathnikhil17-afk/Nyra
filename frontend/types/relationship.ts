export interface UserProfile {
  id: string;
  name: string;
  avatar_url: string | null;
  joined_at: string;
  conversation_count: number;
  relationship_level: string;
  memory_count: number;
}

export interface RelationshipMetric {
  label: string;
  value: number;
  description: string;
}

export interface PersonalityTrait {
  label: string;
  value: string;
  description: string;
}

export interface Milestone {
  id: string;
  title: string;
  description: string;
  date: string;
  icon: string;
}

export interface ConversationInsight {
  label: string;
  value: string;
  detail?: string;
}

export interface Achievement {
  title: string;
  description: string;
}

export interface RelationshipData {
  profile: UserProfile;
  known_through: string[];
  metrics: RelationshipMetric[];
  personality: PersonalityTrait[];
  milestones: Milestone[];
  insights: ConversationInsight[];
  achievements: Achievement[];
  adaptive_summary: string;
}
