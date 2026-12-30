# Somagen Backend

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Google ADK](https://img.shields.io/badge/Google_ADK-4285F4?style=for-the-badge&logo=google&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)
![Firebase](https://img.shields.io/badge/Firebase-FFCA28?style=for-the-badge&logo=firebase&logoColor=black)
![Firestore](https://img.shields.io/badge/Cloud_Firestore-FFCA28?style=for-the-badge&logo=firebase&logoColor=black)
![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-000000?style=for-the-badge&logo=opentelemetry&logoColor=white)
![AsyncIO](https://img.shields.io/badge/AsyncIO-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?style=for-the-badge&logo=grafana&logoColor=white)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)

![Development](https://img.shields.io/badge/Status-Development-orange?style=flat-square)
![License](https://img.shields.io/badge/License-Proprietary-red?style=flat-square)

**Somagen** generates assessment items and solutions for **Uganda's Competency-Based Curriculum**.

## The Problem

Teachers and students find it difficult to create assessment items under the new curriculum. Somagen generates items and solutions guided by UNEB assessment standards, based on requirements gathered from examiners. The project has been reviewed by teachers.

**Live app:** [somagen.vercel.app](https://somagen.vercel.app)

**Frontend code:** [somagen-frontend](https://github.com/Acram123-arch/somagen-frontend)

*This is an independent project and is not officially endorsed by UNEB.*

## Architecture

```mermaid
flowchart TD
    F["Frontend (separate)"] --> API[FastAPI]
    API --> A[Google ADK agent]
    A <--> G[Gemini]
    A <--> T[Tools]
    T <-->|curriculum data| DB[(Firestore)]
    API -.->|traces| O[Grafana]
```

This repository contains the backend only.

## How It Works

1. FastAPI receives a request and checks the user's subscription and usage.
2. The user's session is loaded or created.
3. The ADK agent calls the relevant tool.
4. For item generation, the tool fetches curriculum data from Firestore.
5. Gemini generates the items or solutions, and the response is returned.

## Engineering Highlights

- **Valid curriculum queries:** users pick topics from dropdowns, so names match those in Firestore. If they ask for questions in chat, a tool opens the topic picker.
- **Curriculum rules:** topics with differing assessment objectives cannot be combined.
- **Custom session service:** built on ADK's `BaseSessionService`, with separate app, user and session state stored in Firestore.
- **Observability:** OpenTelemetry traces quota checks, session loading and LLM token usage, and exports them to Grafana. Message content capture is disabled.

## Curriculum Retrieval

For each selected topic, the subject tool collects:

- Assessment objectives and learning outcomes.
- Competencies and topic scope.
- Important curriculum notes.

Topics are fetched concurrently and inserted into a subject-specific prompt, which guides Gemini's output.

## Session Management

The custom `FirebaseServiceSession` supports creating, loading, listing and deleting sessions. State is split into app, user and session scopes, and new events are appended to the stored conversation.

## Testing

API tests are written with `pytest`, with shared setup in `conftest.py`.

## Tech Stack

Python, FastAPI, Google ADK, Gemini, Cloud Firestore, asyncio, OpenTelemetry and pytest.

## Project Structure

```text
somagen-backend/
├── cbc_tutor/
│   ├── agent/
│   │   ├── prompts/
│   │   ├── registry/
│   │   │   └── __init__.py
│   │   ├── services/
│   │   ├── tools/
│   │   │   ├── advanced_solution_gen_tools.py
│   │   │   ├── advanced_tools_arts.py
│   │   │   ├── advanced_tools_sciences.py
│   │   │   └── ordinary_tools_sciences.py
│   │   ├── __init__.py
│   │   ├── agent.py
│   │   └── highlights.py
│   ├── api/
│   └── __init__.py
├── tests/
│   ├── test_api.py
│   └── conftest.py
├── .gitignore
├── LICENSE
├── railpack.json
├── README.md
└── requirements.txt
```

## Next Steps

- Evaluate the quality of generated items and solutions.
- Expand test coverage.
- Add metrics and dashboards.

## License

Proprietary software, shared for portfolio review only. See [LICENSE](LICENSE).
