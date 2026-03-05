# Design Document: NovaOrator

## Overview

NovaOrator is an AI-powered Speech and Debate coaching platform built on AWS services. It captures student speeches via browser/mobile microphone, transcribes them using Amazon Nova Sonic for real-time voice processing, scores them against format-specific rubrics using an Amazon Nova reasoning model, and delivers timestamped actionable feedback. The platform supports multiple NSDA event formats, multi-agent AI coaching (Coach, Judge, Opponent, Speechwriter), gamified practice progression, and accessibility features for speech anxiety and non-native speakers.

The system is designed as a serverless-first architecture using Next.js (TypeScript) on the frontend, Python (3.12+) on the backend with AWS Lambda (or ECS containers for long-running tasks), Amazon DynamoDB for storage, and Amazon S3 for optional audio/PDF storage. The backend uses Python with boto3 for AWS service integration and FastAPI for local development. Privacy is a first-class concern given the target audience includes minors.

### Key Design Decisions

1. **Serverless-first**: Lambda functions for API endpoints minimize cost at low traffic and scale automatically. ECS Fargate reserved for long-running streaming transcription sessions.
2. **Nova Sonic for transcription**: Provides real-time streaming speech-to-text with word-level timestamps, enabling live partial transcript display and post-speech analysis.
3. **Nova reasoning model for scoring**: A strict rubric prompt is sent alongside the transcript to produce calibrated, reproducible scores with justifications.
4. **No raw audio by default**: Audio is streamed and discarded after transcription unless the user explicitly opts in, minimizing data liability for minors.
5. **Format-driven configuration**: All timing, rubric weights, and scoring criteria are driven by a `FormatMode` configuration object, making it straightforward to add new NSDA events.
6. **Multi-agent via prompt specialization**: Coach, Judge, Opponent, and Speechwriter agents share the same Nova model endpoint but use distinct system prompts and context windows.

## Architecture

### High-Level Architecture Diagram

```mermaid
graph TB
    subgraph Client ["Client (Next.js / Mobile)"]
        UI[UI Layer]
        MIC[Mic Capture - WebRTC/MediaRecorder]
        WS[WebSocket Client]
    end

    subgraph API_GW ["AWS API Gateway"]
        REST[REST API]
        WSS[WebSocket API]
    end

    subgraph Compute ["AWS Compute"]
        LambdaAPI[Lambda - REST Handlers]
        LambdaWS[Lambda - WebSocket Handlers]
        ECS[ECS Fargate - Streaming Transcription]
    end

    subgraph AI ["AWS AI Services"]
        NovaSonic[Amazon Nova Sonic - STT]
        NovaReasoning[Amazon Nova Reasoning - Scoring/Agents]
    end

    subgraph Storage ["AWS Storage"]
        DDB[(DynamoDB - Sessions, Scores, Users)]
        S3[(S3 - Audio, PDFs, Exports)]
        CF[CloudFront - Static Assets / Reports]
    end

    subgraph Auth ["Auth & Privacy"]
        Cognito[Amazon Cognito - Auth]
        ConsentDB[(DynamoDB - Consent Records)]
    end

    UI --> MIC
    MIC --> WS
    WS --> WSS
    WSS --> LambdaWS
    LambdaWS --> ECS
    ECS --> NovaSonic
    NovaSonic --> ECS
    ECS --> LambdaWS
    LambdaWS --> WSS
    WSS --> WS

    UI --> REST
    REST --> LambdaAPI
    LambdaAPI --> NovaReasoning
    LambdaAPI --> DDB
    LambdaAPI --> S3
    LambdaAPI --> Cognito

    LambdaAPI --> ConsentDB
    S3 --> CF
```

### Request Flow

1. **Speech Capture**: Client captures audio via MediaRecorder API → streams chunks over WebSocket → ECS Fargate task forwards to Nova Sonic → partial transcripts streamed back to client in real time.
2. **Scoring**: On recording stop, the full transcript is sent via REST to Lambda → Lambda invokes Nova reasoning model with rubric prompt + transcript → scores and justifications returned → stored in DynamoDB.
3. **Feedback**: Lambda post-processes scores into timestamped feedback items → stored alongside session → returned to client.
4. **Agent Interactions**: Client sends agent request (coach/judge/opponent/speechwriter) via REST → Lambda selects agent system prompt → invokes Nova reasoning model → response streamed back.
5. **Export**: Client requests PDF export → Lambda generates PDF from session data → stores in S3 → returns CloudFront URL or generates signed shareable link.


### Infrastructure Cost Management

All AWS services that incur cost are managed through a unified infrastructure script (`infra.py`) that can start and stop the entire stack with a single command. This prevents runaway charges during development and makes demo setup/teardown trivial.

#### Paid Services Inventory

| Service | Cost Model | Start Action | Stop Action |
|---------|-----------|-------------|-------------|
| API Gateway (REST + WebSocket) | Per-request | Deploy via CloudFormation/SAM | Delete stack |
| Lambda Functions | Per-invocation + duration | Deploy via CloudFormation/SAM | Delete stack |
| ECS Fargate Tasks | Per vCPU/memory/hour while running | Start task / set desired count = 1 | Stop task / set desired count = 0 |
| DynamoDB Tables | On-demand per R/W unit | Create tables | Delete tables (or switch to on-demand with no provisioned capacity) |
| S3 Buckets | Per GB stored + requests | Create buckets | Empty + delete buckets |
| CloudFront Distribution | Per request + data transfer | Create distribution | Disable + delete distribution |
| Cognito User Pool | Free tier up to 50k MAU, then per-MAU | Create user pool | Delete user pool |
| Amazon Nova Sonic | Per-second of audio processed | No provisioning needed (pay-per-use) | N/A (no idle cost) |
| Amazon Nova Reasoning | Per-token (input + output) | No provisioning needed (pay-per-use) | N/A (no idle cost) |

#### Script Interface

```bash
# Deploy all infrastructure
python infra.py up --env dev

# Tear down all infrastructure (stops all paid services)
python infra.py down --env dev

# Check status of all services
python infra.py status --env dev

# Stop only compute (ECS tasks) to save cost while keeping data
python infra.py stop-compute --env dev
```

The script uses AWS CloudFormation/SAM under the hood and tags all resources with `project=nova-orator` and `env={dev|staging|prod}` for cost tracking. The `down` command tears down the full stack. The `stop-compute` command is a lighter option that only stops ECS Fargate tasks (the main idle-cost driver) while preserving DynamoDB data and S3 content.
