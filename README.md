# NYRA — ELITE MASTER AI
<img width="1024" height="1536" alt="4" src="https://github.com/user-attachments/assets/d27b3b05-d88b-465d-a1aa-a40336fa180b" />

> "She already knows."

Nyra is a next-generation System Intelligence designed with a cinematic first-principle approach. Built for tactical environments that require both extreme precision and an "Elite" personality engine, Nyra represents the intersection of high-fidelity visual design and resilient agentic intelligence.

---

## 🎬 IDENTITY & VISION

Nyra is not just an interface; she is a presence. The system is designed to evoke a sense of calm, absolute competence, and tactical foresight.

- **IMAX Philosophy**: Every interaction is framed in a 1.43:1 aspect ratio, providing a cinematic field of view that prioritizes immersion.
- **The Soul of the Gaze**: Centered around a fractured-light iris pulsing with a 2-second "breath" cycle, Nyra maintains a constant, simulated awareness of the user.
- **Elite HUD**: A minimalist tactical overlay using Amber Rim lighting and Neon Blue accents (HUD Blue) to provide data without distraction.

---

## 🎨 VISUAL DESIGN SYSTEM

Nyra's aesthetic is governed by a strict design system defined in `globals.css`:

### Color Palette
- **Deep Shadow Black** (`#0A0A0F`): The foundation of the visual void.
- **Neon Blue** (`#0066FF`): Tactical HUD elements and primary focus triggers.
- **Amber Accent** (`#E8A44A`): Secondary rim lighting and critical alerts.
- **Optical White** (`#F4F4F2`): High-legibility typography.

### Cinematic Texture
- **Film Grain ISO 800**: A 15% opacity noise overlay provides a physical, filmic quality to the digital interface, reducing "plastic" digital sheen.
- **Glassmorphism**: Subtle mix-blend-screen layers create depth in the iris and HUD overlays.

### Typography
- **Primary Voice**: `Cormorant Garamond` (Classic, Elegant, Masterful).
- **Tactical Brand**: `Inter` (Precise, Modern, Functional).

---

## 🧠 INTELLIGENCE ARCHITECTURE

Nyra's "brain" is built on a multi-layered resilience model designed for headless and visual environments.

### Personality Engine
A high-fidelity prompt-engineered personality focusing on:
- **Concatenation of Context**: Nyra doesn't just respond; she synthesizes.
- **Tactical Silence**: Knowing when *not* to speak is as important as the response.
- **Resilient Fallback**: Seamless transitions between high-parameter models (OpenAI) and local, low-latency models (Ollama) when connectivity is compromised.

### Core Subsystems
- **Voice Pipeline**: Real-time, low-latency audio processing via LiveKit.
- **Cognitive Memory**: Persistent, context-aware memory powered by `Mem0`.
- **System IQ**: A "Headless" mode for terminal-only operations that retains the full tactical personality of the visual agent.

---

## 🛠️ TECHNICAL STACK

Nyra is built using a modern, elite development environment:

- **Frontend**: Next.js 15 (App Router) + React 19
- **Styling**: Tailwind CSS 4.0 (Custom `@theme` configuration)
- **Real-time**: LiveKit Agent Framework
- **Memory**: Mem0
- **Language**: TypeScript (Strict Mode)

---

## 🚀 GETTING STARTED

### Prerequisites
- Node.js 20+
- LiveKit Cloud or Self-hosted Server
- OpenAI and/or Ollama API Keys

### Installation
1. Clone the repository:
   ```bash
   git clone https://github.com/your-repo/nyra.git
   ```
2. Install dependencies:
   ```bash
   pnpm install
   ```
3. Set up your environment:
   ```bash
   cp .env.example .env.local
   ```
4. Start the development server:
   ```bash
   npm run dev
   ```

---

## 💂 ARCHITECTURE DIAGRAM

```mermaid
graph TD
    User((User)) -->|Voice/Visual| UI[Next.js Interface]
    UI -->|LiveKit| Voice[Voice Pipeline Agent]
    Voice -->|Context| Mem[Mem0 Cognitive Memory]
    Voice -->|Query| LLM{Model Selector}
    LLM -->|Primary| OpenAI[GPT-4o]
    LLM -->|Fallback| Ollama[Llama 3]
    LLM -->|Response| Voice
    Voice -->|Audio| UI
```

---

> [!IMPORTANT]
> Nyra is in active development. Ensure all HUD components are tested within the IMAX container to maintain aspect ratio integrity.
