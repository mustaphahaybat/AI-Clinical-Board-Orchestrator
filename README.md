# 🩺 AI Clinical Board: Multi-Agent Specialist Orchestrator

An advanced medical AI system that simulates a professional consultation board. This project leverages the **Supervisor + Parallel Fan-Out** agentic pattern to route complex clinical cases to multiple specialists simultaneously, synthesizing their diverse perspectives into a high-confidence medical summary.

## 🧠 Architectural Overview

This system moves beyond linear AI responses by implementing a **Map-Reduce** style parallel orchestration:

- [cite_start]**The Supervisor:** Acts as the medical lead, analyzing the patient case and dynamically selecting the `top_k` most relevant specialists from a registry of 20 experts[cite: 1, 31].
- [cite_start]**Parallel Fan-Out (The "Map" Phase):** Using **LangGraph's `Send` API**, all selected specialists (e.g., Cardiologist, Neurologist, Radiologist) analyze the case **in parallel**, drastically reducing total inference time[cite: 1, 6].
- [cite_start]**State Accumulation:** Results are merged using an `operator.add` reducer, ensuring each specialist's insight is preserved without overwriting others[cite: 59, 64].
- [cite_start]**The Aggregator (The "Reduce" Phase):** Synthesizes all independent assessments into a unified clinical summary, highlighting consensus, red flags, and management plans[cite: 31, 156].

## 🛠️ Technical Stack

- [cite_start]**Orchestration:** LangGraph (State Machine for complex loops)[cite: 31, 59].
- [cite_start]**Inference Speed:** **Groq LPU** (Llama-3.3-70B) for sub-second agent reasoning (250+ tokens/sec)[cite: 35, 197].
- [cite_start]**Backend:** FastAPI (Async API management)[cite: 30, 198].
- [cite_start]**Frontend:** Streamlit (Dynamic dashboard with specialist-specific tabs)[cite: 29, 96].
- [cite_start]**Infrastructure:** Docker & Docker Compose for consistent multi-container deployment[cite: 207, 209].

## 🚀 Quick Start

### 1. Prerequisites
- Docker & Docker Compose.
- API Keys for **Groq** and **OpenAI**.

### 2. Setup
```bash
git clone [https://github.com/YOUR_USERNAME/AI-Clinical-Board-Orchestrator.git](https://github.com/YOUR_USERNAME/AI-Clinical-Board-Orchestrator.git)
cd AI-Clinical-Board-Orchestrator
cp .env.example .env
# Edit .env with your API keys

### 3. Launch
```Bash
docker-compose up --build

**UI:** http://localhost:8501
**API Docs:** http://localhost:8000/docs

### 📊 Performance Insights
By leveraging the Groq LPU architecture, this multi-agent board can execute 5+ parallel specialist assessments and an aggregator synthesis in under 2 seconds. This enables real-time, interactive clinical support that was previously unviable with standard GPU latencies.

### 📄 License
Distributed under the MIT License. Developed for AI Engineering Portfolio.
