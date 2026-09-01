'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { apiClient } from '@/lib/utils';
import type { ContextData, Conversation, Message, VoiceState } from '@/types/chat';

export function useConversation() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [sending, setSending] = useState(false);
  const [voiceState, setVoiceState] = useState<VoiceState>('idle');
  const [context, setContext] = useState<ContextData | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = useCallback(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    apiClient
      .get<{ agents: Conversation[] }>('/api/v1/agents', { signal: controller.signal })
      .then((res) => {
        setConversations(res.agents);
        if (res.agents.length > 0 && !activeId) {
          setActiveId(res.agents[0].id);
        }
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!activeId) return;
    setMessages([]);
    const controller = new AbortController();
    apiClient
      .get<{ memories: Message[] }>(`/api/v1/memory?conversation_id=${activeId}&limit=200`, {
        signal: controller.signal,
      })
      .then((res) => {
        setMessages(
          res.memories.map((m) => ({
            id: m.id,
            role: m.role as 'user' | 'assistant',
            content: m.content,
            created_at: m.created_at,
          }))
        );
      })
      .catch((err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
      });
    return () => controller.abort();
  }, [activeId]);

  useEffect(() => {
    if (!activeId) return;
    const controller = new AbortController();
    apiClient
      .get<ContextData>('/api/v1/brain/context', { signal: controller.signal })
      .then(setContext)
      .catch((err) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
      });
    return () => controller.abort();
  }, [activeId]);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  const sendMessage = useCallback(
    async (content: string) => {
      if (!content.trim() || sending) return;
      setSending(true);

      const userMsg: Message = {
        id: crypto.randomUUID(),
        role: 'user',
        content: content.trim(),
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userMsg]);

      try {
        await apiClient.post('/api/v1/memory', {
          content: content.trim(),
          role: 'user',
        });

        const aiMsg: Message = {
          id: crypto.randomUUID(),
          role: 'assistant',
          content: '',
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, aiMsg]);
      } catch {
        setMessages((prev) => prev.filter((m) => m.id !== userMsg.id));
      } finally {
        setSending(false);
      }
    },
    [sending]
  );

  const createConversation = useCallback(async () => {
    try {
      const res = await apiClient.post<{ id: string; title: string }>('/api/v1/agents', {
        title: 'New conversation',
      });
      setConversations((prev) => [
        { ...res, created_at: new Date().toISOString(), updated_at: new Date().toISOString() },
        ...prev,
      ]);
      setActiveId(res.id);
    } catch {}
  }, []);

  const deleteConversation = useCallback(
    async (id: string) => {
      try {
        await apiClient.delete(`/api/v1/agents/${id}`);
        setConversations((prev) => prev.filter((c) => c.id !== id));
        if (activeId === id) {
          setActiveId(null);
          setMessages([]);
        }
      } catch {}
    },
    [activeId]
  );

  const activeConversation = conversations.find((c) => c.id === activeId) ?? null;

  return {
    conversations,
    activeId,
    activeConversation,
    setActiveId,
    messages,
    sending,
    sendMessage,
    createConversation,
    deleteConversation,
    voiceState,
    setVoiceState,
    context,
    bottomRef,
  };
}
