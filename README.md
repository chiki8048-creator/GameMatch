# GameMatch Backend 🎮

**AI-powered game recommendation system** using LangGraph multi-agent architecture.

Steam library analysis + Web search + LLM reasoning to provide personalized game recommendations.

## Features

- 🤖 **Multi-Agent System** - Orchestrator coordinates specialized agents for game discovery, review search, and recommendations
- 🎯 **Personalized Recommendations** - Analyzes your Steam library to understand preferences
- 🔍 **Deep Investigation** - Autonomous research with up to 8 orchestration steps
- ⚡ **Fast Inference** - SambaNova Cloud integration for 5x faster responses
- 🌐 **Steam Integration** - Search games by genre, tag, or get top charts
- 📱 **REST API** - Easy integration with mobile/web frontends

## Architecture

```
┌─────────────────┐
│   Orchestrator  │ ─── Decides next agent based on context
└────────┬────────┘
         │
    ┌────┴────┬─────────────┬────────────┐
    ▼         ▼             ▼            ▼
┌────────┐ ┌────────┐ ┌──────────┐ ┌────────────┐
│ Game   │ │ Review │ │  User    │ │Recommendation│
│Discovery│ │ Search │ │ Profile  │ │   Agent    │
└────────┘ └────────┘ └──────────┘ └────────────┘
    │           │
    ▼           ▼
 Steam API   Serper (Web)
```

## Quick Start

### Prerequisites

- Python 3.12+
- API Keys: SambaNova Cloud or OpenAI, Serper (optional), Steam API (optional for import feature)

### Installation

```bash
git clone https://github.com/YOUR_USERNAME/GameRecommendBackend.git
cd GameRecommendBackend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys
```

### Configuration

Edit `.env` file:

```env
# LLM Provider ("openai" or "sambanova")
LLM_PROVIDER=sambanova

# SambaNova Cloud
SAMBANOVA_API_KEY=your_key_here
SAMBANOVA_MODEL=gpt-oss-120b

# OpenAI (alternative)
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini

# Web Search (Serper)
SERPER_API_KEY=your_key_here

# Steam Import (optional)
STEAM_API_KEY=your_key_here
```

### Run Locally

**Option 1: Using the run script (recommended)**
```bash
python run_local.py
```

**Option 2: Using uvicorn directly**
```bash
uvicorn app.api.main:app --reload --port 8000
```

Access API docs: http://localhost:8000/docs

## API Endpoints

### POST /chat

Send a message to get game recommendations.

```json
{
  "message": "I want to play a TRPG",
  "registered_games": [
    {"name": "FINAL FANTASY X", "appid": "359870", "score": 5}
  ],
  "conversation_history": []
}
```

Response:
```json
{
  "response": "Based on your preference for story-rich RPGs, I recommend...",
  "recommended_games": [
    {
      "name": "Divinity: Original Sin 2",
      "appid": "435150",
      "image_url": "...",
      "store_url": "https://store.steampowered.com/app/435150",
      "reason": "Deep tactical combat and rich storytelling"
    }
  ]
}
```

### POST /steam/import

Import games from Steam library.

```json
{
  "steam_id": "76561198xxxxxxxxx",
  "min_playtime_minutes": 60
}
```

## AWS Lambda Deployment

The project includes Docker configuration for AWS Lambda deployment with Mangum adapter.

See `Dockerfile` and `app/api/main.py` for Lambda handler configuration.

## Tech Stack

- **Framework**: FastAPI + LangGraph
- **LLM**: SambaNova Cloud / OpenAI
- **Search**: Serper API (Google Search)
- **Game Data**: Steam Web API
- **Deployment**: AWS Lambda + Docker

## License

MIT License with No Commercial Use - See [LICENSE](LICENSE) for details.

**Commercial use is prohibited without explicit permission.**
